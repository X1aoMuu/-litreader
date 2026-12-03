"""FastAPI 应用入口。"""
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.routes import router

# 统一日志格式：start.bat 会把输出重定向到 logs\backend.log，
# 有了时间戳和模块名，排查"模型加载慢/预热失败"会更直观。
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def _warmup():
    """后台预热：加载 TF-IDF 索引、句向量模型与文档向量缓存。

    后端重启后首次检索需要加载句向量模型（约数秒），若不预热，
    验收时第一次点击"检索"会有明显等待。此处在后台线程中提前完成加载，
    使服务启动完成后第一次请求即为毫秒级响应。
    """
    try:
        from app.services.index_service import index_service
        from app.services.vector_service import vector_service

        logger.info("[warmup] 正在加载 TF-IDF 索引…")
        index_service.ensure_loaded()
        logger.info("[warmup] TF-IDF 索引就绪（%d 篇文献）", len(index_service.docs))

        logger.info("[warmup] 正在加载句向量模型…")
        if vector_service.available:
            vector_service.encode(["预热查询"])  # 触发模型真正加载并推理一次
            logger.info("[warmup] 句向量模型就绪")

            logger.info("[warmup] 正在加载文档向量缓存…")
            vecs = index_service._get_doc_vectors("sentence-transformers")
            if vecs is not None:
                logger.info("[warmup] 文档向量就绪，矩阵形状 %s", getattr(vecs, "shape", "?"))
        else:
            logger.warning("[warmup] 句向量模型不可用，已降级为 TF-IDF 检索")
    except Exception as e:  # 预热失败不影响服务本身
        logger.warning("[warmup] 预热失败（不影响服务启动）：%s", e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    threading.Thread(target=_warmup, name="warmup", daemon=True).start()
    yield


app = FastAPI(
    title="智能文献阅读助手 API",
    description="提供文献语义检索、关键词提取、摘要生成、文献推荐等 NLP 服务",
    version="1.0.0",
    lifespan=lifespan,
)

# 允许前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")
app.include_router(auth_router, prefix="/api/auth")


@app.get("/")
def root():
    return {"message": "智能文献阅读助手后端服务", "docs": "/docs"}
