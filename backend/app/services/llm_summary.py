"""生成式摘要服务：调用大模型 API 生成摘要（OpenAI 兼容协议）。

- 若配置了 LLM_API_KEY，则调用大模型做生成式摘要。
- 否则返回 None，由调用方降级为本地抽取式摘要（summarizer.py）。
"""
import logging

import requests

from app.core.config import LLM_API_KEY, LLM_API_BASE, LLM_MODEL

logger = logging.getLogger(__name__)

# 摘要提示词：要求生成简洁、连贯的生成式摘要
_SUMMARY_PROMPT = (
    "你是一名学术文献摘要助手。请用简洁、连贯的中文对下面这段学术文本进行摘要，"
    "突出研究背景、方法、结果和结论，控制在 100 字以内，直接输出摘要正文，不要任何解释：\n\n"
)


def generate_abstractive_summary(text: str, max_chars: int = 100):
    """调用大模型生成摘要。无 key 或调用失败时返回 None。"""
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
                    {"role": "system", "content": "你是专业的学术摘要助手。"},
                    {"role": "user", "content": _SUMMARY_PROMPT + text[:4000]},
                ],
                "temperature": 0.3,
                "max_tokens": 256,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()
        return content or None
    except Exception as e:
        logger.warning(f"大模型摘要调用失败，降级为抽取式：{e}")
        return None
