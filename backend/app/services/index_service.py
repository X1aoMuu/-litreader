"""索引服务：加载文献、构建 TF-IDF 向量矩阵，供检索/推荐/关键词使用。

使用内存缓存：首次调用时从 MySQL 加载全部文献并拟合 TF-IDF 向量化器，
之后直接复用，避免重复计算。
"""
import threading
import time
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import KEYWORD_NUM
from app.core.database import get_connection
from app.services.preprocess import tokenize, text_to_words, pos_filter
from app.services.vector_service import vector_service


class IndexService:
    """文献索引与 TF-IDF 服务（单例）。"""

    _instance = None
    _lock = threading.Lock()
    # 索引构建锁：启动预热线程与首个请求线程会同时触发构建，
    # 不加锁时会出现"一个线程正在 fit、另一个线程读 idf_"的竞态。
    _build_lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._loaded = False
        return cls._instance

    def __init__(self):
        if getattr(self, "_loaded", False):
            return
        self.docs = []            # 文献字典列表
        self.corpus = []          # 预处理后的文本（空格分词）
        self.vectorizer = None    # TfidfVectorizer 实例
        self.tfidf_matrix = None  # 文档 TF-IDF 矩阵
        self.vocab = {}           # 词 -> 特征索引
        self.idf = {}             # 词 -> idf 值

    # ---------- 加载与构建 ----------
    def load_documents(self):
        """从 MySQL 加载全部文献。"""
        import pymysql.cursors
        conn = get_connection()
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cur:
                cur.execute(
                    "SELECT id, title, abstract, keywords, category, source, publish_year "
                    "FROM documents ORDER BY id"
                )
                rows = cur.fetchall()
        finally:
            conn.close()
        self.docs = rows
        self.corpus = [
            text_to_words((r["title"] or "") + " " + (r["abstract"] or ""))
            for r in rows
        ]
        return self.docs

    def build_index(self):
        """拟合 TF-IDF 向量化器并生成文档矩阵。"""
        if not self.corpus:
            self.load_documents()
        # min_df=1：语料较小，保留所有词；max_features 控制维度规模
        self.vectorizer = TfidfVectorizer(
            token_pattern=r"(?u)\b\w+\b",
            min_df=1,
            max_df=0.9,
            max_features=20000,
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(self.corpus)
        self.vocab = self.vectorizer.vocabulary_
        idf = self.vectorizer.idf_
        # 反向索引：特征列 -> 词（用于关键词反查，避免 O(n) 扫描）
        self.idx2word = {idx: term for term, idx in self.vocab.items()}
        for term, idx in self.vocab.items():
            self.idf[term] = float(idf[idx])
        self._loaded = True

    def ensure_loaded(self):
        """确保索引已构建（双重检查加锁，线程安全）。"""
        if self._loaded and self.vectorizer is not None:
            return
        with IndexService._build_lock:
            if self._loaded and self.vectorizer is not None:
                return
            self.load_documents()
            self.build_index()

    # ---------- 检索 ----------
    def search(self, query: str, top_k: int = 10, mode: str = "hybrid"):
        """根据查询返回最相关的文献。

        mode:
          - keyword: 仅按关键词命中（词级布尔匹配）
          - semantic: 语义检索（优先句子嵌入向量，降级到 TF-IDF 余弦）
          - hybrid: 语义 + 关键词加权融合（默认）
        """
        self.ensure_loaded()
        q_words = tokenize(query)
        if not q_words:
            return []

        if mode in ("semantic", "hybrid"):
            semantic_scores = self._semantic_scores(query, q_words)
        else:
            semantic_scores = None

        if mode == "semantic":
            scores = semantic_scores
        elif mode == "keyword":
            scores = self._keyword_scores(q_words)
        else:  # hybrid
            kw_score = self._keyword_scores(q_words)
            scores = 0.5 * semantic_scores + 0.5 * kw_score

        order = np.argsort(-scores)[:top_k]
        results = []
        for i in order:
            if scores[i] <= 0:
                continue
            d = dict(self.docs[i])
            d["score"] = round(float(scores[i]), 4)
            results.append(d)
        return results

    def _keyword_scores(self, q_words):
        """关键词命中得分：命中的词其 idf 之和。"""
        kw_score = np.zeros(len(self.docs))
        for w in q_words:
            if w in self.vocab:
                idx = self.vocab[w]
                kw_score += np.asarray(self.tfidf_matrix[:, idx].todense()).ravel()
        return kw_score / (kw_score.max() + 1e-9)

    def _semantic_scores(self, query, q_words):
        """语义相似度得分：优先句子嵌入，降级 TF-IDF 余弦。"""
        # 尝试真·语义向量
        query_vec, backend = vector_service.encode([query])
        if query_vec is not None:
            # 需要文献的语义向量；从缓存读取或首次构建
            doc_vecs = self._get_doc_vectors(backend)
            sims = query_vec @ doc_vecs.T  # 已归一化，点积即余弦
            return np.asarray(sims).ravel()
        # 降级：TF-IDF 余弦相似度
        q_vec = self.vectorizer.transform([" ".join(q_words)])
        sims = cosine_similarity(q_vec, self.tfidf_matrix)[0]
        return sims

    def _get_doc_vectors(self, backend):
        """获取（或构建并缓存）文献的语义向量矩阵。优先读磁盘缓存。"""
        if getattr(self, "_doc_vectors", None) is not None:
            return self._doc_vectors
        with IndexService._build_lock:
            if getattr(self, "_doc_vectors", None) is not None:
                return self._doc_vectors
            # 先尝试从磁盘缓存加载
            cached = vector_service.load_cached_vectors()
            if cached is not None and len(cached) == len(self.docs):
                self._doc_vectors = cached
                return cached
            texts = [
                (r["title"] or "") + " " + (r["abstract"] or "")
                for r in self.docs
            ]
            vecs, _ = vector_service.encode(texts)
            if vecs is not None:
                self._doc_vectors = vecs
                vector_service.save_vectors(vecs)
            else:
                return None
        return getattr(self, "_doc_vectors", None)

    # ---------- 关键词提取 ----------
    def extract_keywords(self, text: str, method: str = "tfidf", top_k: int = KEYWORD_NUM):
        """提取关键词。

        method:
          - tfidf: 按词性过滤后词的 TF-IDF 权重排序
          - textrank: 基于词共现图迭代排序
        """
        words = pos_filter(text)
        if not words:
            return []
        if method == "textrank":
            return self._textrank(words, top_k)
        return self._tfidf_words(words, top_k)

    def _tfidf_words(self, words, top_k):
        """基于 TF × IDF 权重提取关键词。

        对输入文本中的每个词：TF 为词频（归一化），IDF 为全局逆文档频率。
        IDF 来自语料库统计，可有效压低高频泛词的权重，突出领域专有词。
        """
        self.ensure_loaded()
        from collections import Counter
        term_freq = Counter(words)
        total = sum(term_freq.values()) or 1
        scored = []
        for term, freq in term_freq.items():
            tf = freq / total
            idf = self.idf.get(term, 0.0)
            weight = tf * idf
            scored.append((term, weight))
        scored.sort(key=lambda x: -x[1])
        return [(w, round(s, 4)) for w, s in scored[:top_k]]

    def _textrank(self, words, top_k):
        """基于 TextRank（词共现图）提取关键词。"""
        from collections import defaultdict
        window = 5
        graph = defaultdict(lambda: defaultdict(float))
        for i in range(len(words)):
            for j in range(i + 1, min(i + window, len(words))):
                a, b = words[i], words[j]
                if a == b:
                    continue
                graph[a][b] += 1.0
                graph[b][a] += 1.0
        # 迭代打分
        d = 0.85
        scores = {w: 1.0 for w in graph}
        for _ in range(20):
            new_scores = {}
            for node in graph:
                s = 1 - d
                for nb, w in graph[node].items():
                    denom = sum(graph[nb].values()) or 1.0
                    s += d * (w / denom) * scores[nb]
                new_scores[node] = s
            scores = new_scores
        ranked = sorted(scores.items(), key=lambda x: -x[1])[:top_k]
        return [(w, round(s, 4)) for w, s in ranked]

    # ---------- 文献详情 ----------
    def get(self, doc_id: int):
        """按 ID 取单篇文献（详情页用）。"""
        self.ensure_loaded()
        for d in self.docs:
            if d["id"] == doc_id:
                return dict(d)
        return None

    # ---------- 推荐 ----------
    def recommend(self, doc_id: int, top_k: int = 5):
        """基于相似度推荐与某文献最相近的其他文献。"""
        self.ensure_loaded()
        # 定位目标文献在矩阵中的行
        target_idx = None
        for i, d in enumerate(self.docs):
            if d["id"] == doc_id:
                target_idx = i
                break
        if target_idx is None:
            return None, []
        sims = cosine_similarity(
            self.tfidf_matrix[target_idx], self.tfidf_matrix
        )[0]
        order = np.argsort(-sims)
        results = []
        for i in order:
            if len(results) >= top_k:
                break
            if i == target_idx:
                continue
            if sims[i] <= 0:
                continue
            d = dict(self.docs[i])
            d["score"] = round(float(sims[i]), 4)
            results.append(d)
        return dict(self.docs[target_idx]), results


index_service = IndexService()


# 为 database.py 中 pymysql 字典游标提供兼容
import pymysql.cursors  # noqa
