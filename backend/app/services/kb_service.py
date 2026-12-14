"""知识库服务：把文献库与人工录入的知识条目统一成「知识块」，提供混合检索。

知识块有两个来源：
  1. documents 表  —— 39 篇文献，每篇一个知识块（标题 + 摘要 + 关键词），source_type='paper'
  2. kb_entries 表 —— 页面上人工新增的条目，按 400 字切分，source_type='entry'

检索采用「语义向量 + 词面覆盖」混合打分：
    score = 0.7 * cos(question, chunk) + 0.3 * 词面覆盖率

- 语义部分复用 vector_service（text2vec-base-chinese，768 维），
  文献/条目向量缓存在 data/kb_vectors.npz，用知识块签名校验，
  知识库增删后签名变化会自动重建，避免读到过期向量。
- 模型不可用时自动降级为纯词面检索，保证问答功能始终可用。
"""
import hashlib
import logging
import threading

import numpy as np
import pymysql.cursors

from app.core.config import KB_VECTOR_CACHE, QA_MIN_SCORE
from app.core.database import get_connection
from app.services.preprocess import tokenize
from app.services.vector_service import vector_service

logger = logging.getLogger(__name__)

# 长条目按句子累加切块，单块不超过 400 字：块太大检索会失焦，太小会丢上下文
ENTRY_CHUNK_CHARS = 400

# 混合打分权重
SEMANTIC_WEIGHT = 0.7
LEXICAL_WEIGHT = 0.3


def split_text(text: str, limit: int = ENTRY_CHUNK_CHARS):
    """把长文本按句子切分为不超过 limit 字的片段。"""
    from app.services.summarizer import split_sentences

    text = (text or "").strip()
    if not text:
        return []
    sentences = split_sentences(text) or [text]
    chunks, buf = [], ""
    for sent in sentences:
        if len(buf) + len(sent) <= limit:
            buf += sent
            continue
        if buf:
            chunks.append(buf)
            buf = ""
        # 单句本身超长时硬切，避免整段被丢弃
        while len(sent) > limit:
            chunks.append(sent[:limit])
            sent = sent[limit:]
        buf = sent
    if buf:
        chunks.append(buf)
    return chunks


class KBService:
    """知识库索引服务（单例）。"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._inited = False
        return cls._instance

    def __init__(self):
        if self._inited:
            return
        self._inited = True
        self.chunks = []        # 知识块列表
        self.vectors = None     # 知识块向量矩阵（N x D），模型不可用时为 None
        self._word_sets = []    # 每块的词集合，用于词面打分
        self._sig = None        # 知识块签名，用于判断缓存是否过期
        self._index_lock = threading.Lock()

    # ---------- 知识块加载 ----------
    def _load_chunks(self):
        """从 documents + kb_entries 组装知识块。"""
        chunks = []
        conn = get_connection()
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cur:
                cur.execute(
                    "SELECT id, title, abstract, keywords, category, publish_year "
                    "FROM documents ORDER BY id"
                )
                for r in cur.fetchall():
                    abstract = (r["abstract"] or "").strip()
                    chunks.append({
                        "cid": f"doc:{r['id']}",
                        "source_type": "paper",
                        "ref_id": r["id"],
                        "title": r["title"] or "",
                        "content": abstract,
                        "tags": r["keywords"] or "",
                        "category": r["category"] or "",
                        "publish_year": r["publish_year"],
                    })

                cur.execute("SELECT id, title, content, tags, created_by FROM kb_entries ORDER BY id")
                for r in cur.fetchall():
                    segments = split_text(r["content"])
                    for i, seg in enumerate(segments):
                        chunks.append({
                            "cid": f"kb:{r['id']}#{i}",
                            "source_type": "entry",
                            "ref_id": r["id"],
                            "title": r["title"] or "",
                            "content": seg,
                            "tags": r["tags"] or "",
                            "category": "知识条目",
                            "publish_year": None,
                        })
        finally:
            conn.close()
        return chunks

    @staticmethod
    def _signature(chunks):
        """知识块签名：块集合变化（增删改）时签名随之变化。"""
        h = hashlib.md5()
        for c in chunks:
            h.update(c["cid"].encode("utf-8"))
            h.update(c["title"].encode("utf-8"))
            h.update(str(len(c["content"])).encode("utf-8"))
        return h.hexdigest()

    @staticmethod
    def _embed_text(chunk):
        """参与向量编码的文本：标题权重高，放在最前面。"""
        return f"{chunk['title']}\n{chunk['tags']}\n{chunk['content']}"

    # ---------- 向量缓存 ----------
    def _load_cache(self, sig):
        import os

        if not os.path.exists(KB_VECTOR_CACHE):
            return None
        try:
            data = np.load(KB_VECTOR_CACHE, allow_pickle=False)
            if str(data["signature"]) != sig:
                return None
            return data["vectors"]
        except Exception as e:
            logger.warning("读取知识库向量缓存失败：%s", e)
            return None

    def _save_cache(self, vectors, sig):
        try:
            np.savez_compressed(
                KB_VECTOR_CACHE, vectors=vectors, signature=np.array(sig)
            )
        except Exception as e:
            logger.warning("写入知识库向量缓存失败：%s", e)

    # ---------- 索引构建 ----------
    def ensure_index(self, force: bool = False):
        """确保知识块与向量矩阵就绪；force=True 强制重建。"""
        with self._index_lock:
            chunks = self._load_chunks()
            sig = self._signature(chunks)
            if not force and sig == self._sig and (self.vectors is not None or not chunks):
                return

            vectors = None
            if chunks:
                cached = None if force else self._load_cache(sig)
                if cached is not None and len(cached) == len(chunks):
                    vectors = cached
                    logger.info("知识库向量缓存命中（%d 块）", len(chunks))
                else:
                    texts = [self._embed_text(c) for c in chunks]
                    vectors, backend = vector_service.encode(texts)
                    if vectors is not None:
                        self._save_cache(vectors, sig)
                        logger.info("知识库向量已构建（%d 块，后端 %s）", len(chunks), backend)

            self.chunks = chunks
            self._word_sets = [set(tokenize(self._embed_text(c))) for c in chunks]
            self.vectors = vectors
            self._sig = sig
            logger.info(
                "知识库就绪：%d 个知识块，向量%s",
                len(chunks), "已就绪" if vectors is not None else "不可用（降级为词面检索）",
            )

    def invalidate(self):
        """知识库变更后调用，使下次 ensure_index 重建。"""
        self._sig = None
        self.vectors = None

    # ---------- 检索 ----------
    def retrieve(self, question: str, top_k: int = 3):
        """检索与问题最相关的知识块，返回带得分的列表。"""
        if not question or not question.strip():
            return []
        self.ensure_index()
        if not self.chunks:
            return []

        q_words = set(tokenize(question))
        n = len(self.chunks)

        # 词面得分：问题词被知识块覆盖的比例
        lexical = np.zeros(n, dtype="float32")
        if q_words:
            for i, words in enumerate(self._word_sets):
                if words:
                    lexical[i] = len(q_words & words) / len(q_words)

        # 语义得分：归一化向量点积即余弦相似度
        semantic = None
        if self.vectors is not None:
            qv, _ = vector_service.encode([question])
            if qv is not None:
                semantic = np.asarray(self.vectors @ qv[0], dtype="float32")

        if semantic is not None:
            scores = SEMANTIC_WEIGHT * semantic + LEXICAL_WEIGHT * lexical
        else:
            scores = lexical

        order = np.argsort(-scores)
        results = []
        for i in order:
            if len(results) >= top_k:
                break
            score = float(scores[i])
            if score < QA_MIN_SCORE or score <= 0:
                continue
            c = self.chunks[i]
            results.append({
                "source_type": c["source_type"],
                "ref_id": c["ref_id"],
                "title": c["title"],
                "snippet": c["content"][:180],
                "content": c["content"],
                "tags": c["tags"],
                "category": c["category"],
                "publish_year": c["publish_year"],
                "score": round(score, 4),
            })
        return results

    # ---------- 知识条目管理 ----------
    def add_entry(self, title: str, content: str, tags: str = "", user: str = ""):
        """新增知识条目；标题重复时抛 ValueError。"""
        title = (title or "").strip()
        content = (content or "").strip()
        if not title or not content:
            raise ValueError("标题和内容不能为空")
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM kb_entries WHERE title=%s", (title,))
                if cur.fetchone():
                    raise ValueError("该标题的知识条目已存在")
                cur.execute(
                    "INSERT INTO kb_entries (title, content, tags, source, created_by) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (title, content, (tags or "").strip(), "manual", user),
                )
                entry_id = cur.lastrowid
            conn.commit()
        finally:
            conn.close()
        self.invalidate()
        return entry_id

    def delete_entry(self, entry_id: int):
        """删除知识条目，返回是否删除成功。"""
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM kb_entries WHERE id=%s", (entry_id,))
                deleted = cur.rowcount > 0
            conn.commit()
        finally:
            conn.close()
        if deleted:
            self.invalidate()
        return deleted

    def list_entries(self, keyword: str = "", limit: int = 20, offset: int = 0):
        """分页列出人工知识条目（附内容长度，便于前端展示）。"""
        conn = get_connection()
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cur:
                where, params = "", []
                if keyword:
                    where = "WHERE title LIKE %s OR content LIKE %s OR tags LIKE %s"
                    like = f"%{keyword}%"
                    params = [like, like, like]
                cur.execute(f"SELECT COUNT(*) AS c FROM kb_entries {where}", params)
                total = cur.fetchone()["c"]
                cur.execute(
                    f"SELECT id, title, content, tags, created_by, created_at "
                    f"FROM kb_entries {where} ORDER BY id DESC LIMIT %s OFFSET %s",
                    params + [limit, offset],
                )
                rows = cur.fetchall()
        finally:
            conn.close()
        for r in rows:
            r["content_len"] = len(r["content"] or "")
            if r.get("created_at") is not None:
                r["created_at"] = r["created_at"].strftime("%Y-%m-%d %H:%M")
        return total, rows

    def stats(self):
        """知识库概览，供前端面板展示。"""
        self.ensure_index()
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM documents")
                paper_count = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM kb_entries")
                entry_count = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM qa_history")
                qa_count = cur.fetchone()[0]
        finally:
            conn.close()
        return {
            "paper_count": paper_count,
            "entry_count": entry_count,
            "chunk_count": len(self.chunks),
            "qa_count": qa_count,
            "semantic_ready": self.vectors is not None,
        }


kb_service = KBService()
