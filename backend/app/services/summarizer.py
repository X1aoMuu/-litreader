"""摘要生成服务：抽取式摘要（TextRank / LSA）。"""
import re
from collections import defaultdict
import numpy as np

from app.services.preprocess import tokenize


def split_sentences(text: str):
    """将文本按中文句号、问号、感叹号等切分为句子。"""
    text = re.sub(r"\s+", " ", text).strip()
    # 按常见中英文标点切分
    parts = re.split(r"(?<=[。！？!?；;])\s*", text)
    sentences = [p.strip() for p in parts if len(p.strip()) >= 5]
    return sentences


def _textrank_summary(sentences, num):
    """TextRank：句子为节点，相似度为边，迭代打分选关键句。"""
    n = len(sentences)
    if n <= num:
        return sentences

    # 句子词集
    word_sets = [set(tokenize(s)) for s in sentences]
    # 相似度矩阵（基于词集 Jaccard 相似度）
    sim = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            if not word_sets[i] or not word_sets[j]:
                continue
            inter = len(word_sets[i] & word_sets[j])
            union = len(word_sets[i] | word_sets[j])
            val = inter / union if union else 0.0
            sim[i][j] = sim[j][i] = val

    # 归一化后迭代打分
    for i in range(n):
        total = sim[i].sum()
        if total > 0:
            sim[i] /= total

    scores = np.ones(n)
    d = 0.85
    for _ in range(50):
        scores = (1 - d) + d * sim.T.dot(scores)

    ranked = sorted(range(n), key=lambda i: -scores[i])
    chosen = sorted(ranked[:num])  # 按原文顺序输出
    return [sentences[i] for i in chosen]


def _lsa_summary(sentences, num):
    """LSA：对句-词矩阵做 SVD，取主成分对应的关键句。"""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.decomposition import TruncatedSVD

    n = len(sentences)
    if n <= num:
        return sentences

    # 以句子为"文档"构建 TF-IDF 矩阵
    vec = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b")
    mat = vec.fit_transform(sentences)

    n_components = min(num, mat.shape[0] - 1, mat.shape[1])
    if n_components < 1:
        return sentences[:num]

    svd = TruncatedSVD(n_components=n_components, random_state=42)
    svd.fit(mat)
    # 句子在主成分上的得分：取各句在 SVD 空间中的向量长度
    latent = svd.transform(mat)
    scores = np.linalg.norm(latent, axis=1)

    ranked = sorted(range(n), key=lambda i: -scores[i])
    chosen = sorted(ranked[:num])
    return [sentences[i] for i in chosen]


def generate_summary(text: str, method: str = "textrank", num_sentences: int = 3):
    """生成抽取式摘要。返回摘要文本和句子列表。"""
    sentences = split_sentences(text)
    if not sentences:
        return "", []
    if method == "lsa":
        chosen = _lsa_summary(sentences, num_sentences)
    else:
        chosen = _textrank_summary(sentences, num_sentences)
    return "".join(chosen), chosen
