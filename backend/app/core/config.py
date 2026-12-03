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
