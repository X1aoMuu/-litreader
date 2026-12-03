"""文本预处理：中文分词 + 去停用词 + 自定义词典。"""
import os
import jieba
import jieba.posseg as pseg

from app.core.config import STOPWORDS_FILE

# 学术/专业领域自定义词典（提升分词准确率）
# (词, 词性, 词频) —— 词性用于 posseg，词频用于 jieba 合并
DOMAIN_WORDS = [
    ("深度学习", "n", 1000),
    ("机器学习", "n", 1000),
    ("自然语言处理", "nz", 1000),
    ("神经网络", "n", 1000),
    ("注意力机制", "n", 1000),
    ("卷积神经网络", "nz", 1000),
    ("循环神经网络", "nz", 1000),
    ("预训练模型", "n", 1000),
    ("词向量", "n", 1000),
    ("命名实体识别", "nz", 1000),
    ("情感分析", "nz", 1000),
    ("文本分类", "nz", 1000),
    ("信息抽取", "nz", 1000),
    ("知识图谱", "n", 1000),
    ("强化学习", "n", 1000),
    ("计算机视觉", "n", 1000),
    ("图像分类", "nz", 1000),
    ("图像分割", "nz", 1000),
    ("目标检测", "nz", 1000),
    ("图神经网络", "nz", 1000),
    ("迁移学习", "n", 1000),
    ("残差网络", "n", 1000),
    ("机器翻译", "nz", 1000),
    ("文本摘要", "nz", 1000),
    ("关键词提取", "nz", 1000),
    ("文本挖掘", "nz", 1000),
    ("推荐系统", "nz", 1000),
    ("协同过滤", "nz", 1000),
    ("数据挖掘", "nz", 1000),
    ("时间序列", "nz", 1000),
    ("知识蒸馏", "nz", 1000),
    ("模型压缩", "nz", 1000),
    ("智能问答", "nz", 1000),
    ("关系抽取", "nz", 1000),
    ("实体链接", "nz", 1000),
    ("中文分词", "nz", 1000),
    ("序列标注", "nz", 1000),
    ("生成式对抗网络", "nz", 1000),
    ("长短期记忆", "nz", 1000),
    ("大数据", "n", 1000),
]
for _w, _flag, _freq in DOMAIN_WORDS:
    jieba.add_word(_w, freq=_freq, tag=_flag)


def load_stopwords(path: str = None):
    """加载停用词表（兼容 UTF-8 与 GBK 编码）。"""
    path = path or STOPWORDS_FILE
    words = set()
    if os.path.exists(path):
        for enc in ("utf-8", "gbk", "gb18030"):
            try:
                with open(path, "r", encoding=enc) as f:
                    for line in f:
                        w = line.strip()
                        if w:
                            words.add(w)
                break
            except UnicodeDecodeError:
                continue
    # 兜底：内置少量通用停用词
    words |= {"的", "了", "和", "是", "在", "与", "及", "或", "对", "为",
              "等", "通过", "进行", "一个", "一种", "我们", "本文", "研究"}
    return words


_STOPWORDS = load_stopwords()


def tokenize(text: str, remove_stopwords: bool = True):
    """对文本进行分词，返回词列表。"""
    if not text:
        return []
    words = jieba.lcut(text)
    words = [w.strip() for w in words if w.strip()]
    if remove_stopwords:
        words = [w for w in words if w not in _STOPWORDS and len(w) > 1]
    return words


# 关键词提取时保留的词性：只保留名词性成分和英文等实义概念词，
# 去掉动词/动名词（如"进展""发展""引入"等泛词），让关键词更聚焦于领域概念。
_KEEP_POS = {"n", "nr", "ns", "nt", "nz", "eng", "i", "j", "l"}


def pos_filter(text: str, remove_stopwords: bool = True):
    """带词性标注的分词，仅保留实义词（名词/动词/英文等），用于关键词提取。"""
    if not text:
        return []
    result = []
    for word, flag in pseg.cut(text):
        word = word.strip()
        if not word or len(word) <= 1:
            continue
        if remove_stopwords and word in _STOPWORDS:
            continue
        if flag in _KEEP_POS or word.lower() in {"imagenet", "bert", "gpt"}:
            result.append(word)
    return result


def text_to_words(text: str):
    """将文本转为空格分隔的字符串，用于 TF-IDF 向量化。"""
    return " ".join(tokenize(text))
