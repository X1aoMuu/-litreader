"""智能问答服务（RAG）：检索知识块 → 组装上下文 → 生成回答。

回答有两条路径，保证「有 key 能用、没 key 也能演示」：
  1. 生成式：调用大模型（OpenAI 兼容协议），把检索到的知识块作为上下文，
     要求模型只依据资料作答，并用 [编号] 标注来源，抑制幻觉。
  2. 抽取式降级：未配置 LLM_API_KEY 或调用失败时，从知识块中挑选与问题
     最相关的句子组织成要点式回答。这是经典的抽取式问答思路，
     虽然不如生成式流畅，但答案完全来自知识库，可追溯、不会编造。

两种路径都会把问答记录写入 qa_history，便于统计与前端展示。
"""
import logging
import re
import time

import requests

from app.core.config import (
    LLM_API_BASE,
    LLM_API_KEY,
    LLM_MODEL,
    QA_CONTEXT_CHARS,
    QA_LOW_CONF,
    QA_MAX_TOP_K,
    QA_TOP_K,
)
from app.core.database import get_connection
from app.services.kb_service import kb_service
from app.services.preprocess import tokenize
from app.services.summarizer import split_sentences

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "你是「智能文献阅读助手」的知识库问答模块，面向自然语言处理方向的学习者。"
    "你必须严格依据给定的资料回答，不允许使用资料之外的知识，也不允许编造数据。"
)

_ANSWER_PROMPT = """请依据下面提供的知识库资料回答问题。

【知识库资料】
{context}

【问题】
{question}

【回答要求】
1. 只使用资料中的信息；资料不足时，明确说明“知识库中没有足够信息”，再给出最接近的相关内容，不要硬编。
2. 用中文回答，先给结论再展开，分点陈述，总字数控制在 300 字以内。
3. 每个要点末尾用 [编号] 标注来源，编号对应资料前的序号。
4. 不要重复问题，不要输出“根据资料”以外的客套话。"""


def _build_context(chunks):
    """把知识块拼成带编号的上下文，超出长度上限时截断。"""
    parts, used, total = [], [], 0
    for i, c in enumerate(chunks, 1):
        block = f"[{i}] 《{c['title']}》（{c['category'] or '资料'}）\n{c['content']}"
        if total + len(block) > QA_CONTEXT_CHARS:
            remain = QA_CONTEXT_CHARS - total
            if remain < 80:
                break
            block = block[:remain] + "…"
        parts.append(block)
        used.append(c)
        total += len(block)
        if total >= QA_CONTEXT_CHARS:
            break
    return "\n\n".join(parts), used


def _call_llm(question: str, context: str):
    """调用大模型生成回答；未配置 key 或失败时返回 None。"""
    if not LLM_API_KEY:
        return None
    try:
        resp = requests.post(
            f"{LLM_API_BASE.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": LLM_MODEL,
                "messages": [
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": _ANSWER_PROMPT.format(
                        context=context, question=question)},
                ],
                "temperature": 0.2,
                "max_tokens": 700,
            },
            timeout=45,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"].strip()
        return content or None
    except Exception as e:
        logger.warning("大模型问答调用失败，降级为抽取式：%s", e)
        return None


def _score_sentence(sentence: str, q_words: set, position: int):
    """句子与问题的匹配度：词面覆盖为主，首句与长度适中略加分。"""
    words = set(tokenize(sentence))
    if not words:
        return 0.0
    overlap = len(q_words & words) / len(q_words) if q_words else 0.0
    length_bonus = 0.05 if 15 <= len(sentence) <= 120 else 0.0
    position_bonus = 0.05 if position == 0 else 0.0
    return overlap + length_bonus + position_bonus


def _extractive_answer(question: str, chunks):
    """抽取式降级：每个知识块挑一句最相关的原文，组织成要点式回答。"""
    q_words = set(tokenize(question))
    points = []
    for i, c in enumerate(chunks, 1):
        sentences = split_sentences(c["content"]) or [c["content"]]
        best, best_score = None, -1.0
        for pos, sent in enumerate(sentences):
            score = _score_sentence(sent, q_words, pos)
            if score > best_score:
                best, best_score = sent, score
        if best:
            points.append(f"{len(points) + 1}. {best}（来源：《{c['title']}》[{i}]）")
        if len(points) >= 3:
            break

    if not points:
        return "知识库中暂未检索到与该问题相关的内容，请换个说法或先向知识库补充资料。"

    head = f"根据知识库检索到的 {len(chunks)} 条资料，与「{question}」相关的内容如下："
    tail = (
        "\n\n说明：当前未配置大模型 API Key，以上为基于知识库的抽取式回答"
        "（答案句子均来自原文，可点击下方引用查看出处）；"
        "配置 LITREADER_LLM_API_KEY 后可切换为生成式回答。"
    )
    return head + "\n\n" + "\n".join(points) + tail


def _save_history(question, answer, citations, mode, elapsed_ms, user):
    """写入问答历史，失败不影响主流程。"""
    try:
        refs = ";".join(
            f"{'doc' if c['source_type'] == 'paper' else 'kb'}:{c['ref_id']}"
            for c in citations
        )[:2000]
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO qa_history (question, answer, citations, mode, elapsed_ms, created_by) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (question[:1000], answer, refs, mode, elapsed_ms, user or ""),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        logger.warning("写入问答历史失败：%s", e)


def ask(question: str, top_k: int = QA_TOP_K, user: str = ""):
    """知识库问答主入口：检索 → 生成/抽取 → 记录 → 返回。"""
    start = time.time()
    question = (question or "").strip()
    top_k = max(1, min(int(top_k or QA_TOP_K), QA_MAX_TOP_K))

    chunks = kb_service.retrieve(question, top_k)
    citations = [
        {
            "source_type": c["source_type"],
            "ref_id": c["ref_id"],
            "title": c["title"],
            "snippet": c["snippet"],
            "score": c["score"],
            "category": c["category"],
            "publish_year": c["publish_year"],
        }
        for c in chunks
    ]

    if not chunks:
        answer = (
            "知识库中没有检索到与该问题相关的内容。\n\n"
            "可以尝试：① 换用更具体的术语（如「注意力机制」而不是「那个方法」）；"
            "② 在右侧「知识库」面板新增一条相关知识；③ 确认文献库已完成导入。"
        )
        mode, model = "no-context", "-"
    else:
        context, used = _build_context(chunks)
        # 上下文可能因长度截断而少用几块，引用同步裁剪，保证编号与引用一一对应
        if len(used) < len(citations):
            citations = citations[: len(used)]
        # 语义检索对任何问题都会给出正分，低分时如实提示"没有直接相关资料"，
        # 避免"什么都能答"的假象（这是 RAG 系统里常被忽略的诚实性问题）。
        low_conf = chunks[0]["score"] < QA_LOW_CONF
        generated = _call_llm(question, context)
        if generated:
            answer, mode, model = generated, "generative", LLM_MODEL
        else:
            answer, mode, model = _extractive_answer(question, used), "extractive", "本地抽取式"
        if low_conf:
            answer = (
                f"知识库中没有与「{question}」直接相关的资料，以下是最接近的内容，仅供参考：\n\n"
                + answer
            )

    elapsed = round((time.time() - start) * 1000, 2)
    _save_history(question, answer, citations, mode, elapsed, user)

    return {
        "answer": answer,
        "citations": citations,
        "mode": mode,
        "model": model,
        "used_chunks": len(citations),
        "elapsed_ms": elapsed,
        "has_llm_key": bool(LLM_API_KEY),
    }
