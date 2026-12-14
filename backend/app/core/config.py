"""全局配置：数据库连接、应用参数等。"""
import os

# ---- 数据库配置 ----
# 通过环境变量可覆盖，便于不同成员本机运行
DB_CONFIG = {
    "host": os.getenv("LITREADER_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("LITREADER_DB_PORT", "3306")),
    "user": os.getenv("LITREADER_DB_USER", "root"),
    "password": os.getenv("LITREADER_DB_PASSWORD", "123456"),
    "database": os.getenv("LITREADER_DB_NAME", "litreader"),
    "charset": "utf8mb4",
}

# ---- 语料路径 ----
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")

# ---- NLP 参数 ----
STOPWORDS_FILE = os.path.join(DATA_DIR, "stopwords.txt")
TOP_K_DEFAULT = 10          # 检索/推荐默认返回条数
KEYWORD_NUM = 8             # 关键词提取默认数量
SUMMARY_SENT_NUM = 3        # 摘要默认句数

# ---- 大模型 API（生成式摘要，可选）----
# 兼容 OpenAI 接口规范，可填入通义千问(DashScope)、DeepSeek、智谱等。
# 留空则自动降级为本地抽取式摘要。
LLM_API_KEY = os.getenv("LITREADER_LLM_API_KEY", "")
LLM_API_BASE = os.getenv("LITREADER_LLM_API_BASE", "https://dashscope.aliyuncs.com/compatible-mode/v1")
LLM_MODEL = os.getenv("LITREADER_LLM_MODEL", "qwen-plus")

# ---- 智能问答（RAG）----
# 知识块 = 文献（标题+摘要+关键词） + 人工录入的知识条目，统一编码后存向量缓存。
KB_VECTOR_CACHE = os.path.join(DATA_DIR, "kb_vectors.npz")
QA_TOP_K = 3                 # 默认召回知识块数
QA_MAX_TOP_K = 8             # 召回条数上限
QA_CONTEXT_CHARS = 2400      # 拼进提示词的上下文长度上限（防止超长）
# 相关性阈值（实测：真正相关 0.68~0.74，间接相关 0.53~0.58，
# 术语相近但领域无关 0.38~0.41，日常无关 ~0.18）
QA_MIN_SCORE = 0.30          # 低于此分直接丢弃，视为未命中知识库
QA_LOW_CONF = 0.50           # 低于此分仍作答，但提示"没有直接相关的资料"
