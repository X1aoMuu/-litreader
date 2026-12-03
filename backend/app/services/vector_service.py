"""向量检索服务：基于句子嵌入的语义检索。

设计：可插拔的 embedding 后端。
- 优先使用 sentence-transformers 本地模型做真正的语义向量（余弦/点积检索）。
- 若模型不可用，自动降级到 TF-IDF 词向量（由 index_service 提供），保证系统始终可运行。

embedding 结果缓存到磁盘（.npz），避免每次重启后重新编码全部文献。
"""
import logging
import os
import threading

import numpy as np

from app.core.config import DATA_DIR

logger = logging.getLogger(__name__)

# 语义向量缓存文件
_VEC_CACHE = os.path.join(DATA_DIR, "doc_vectors.npz")


class VectorSearchService:
    """语义向量检索服务（单例）。"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        # 单例模式：__new__ 保证只创建一个实例，但每次调用 VectorSearchService()
        # 仍会执行 __init__。这里加保护，避免重复初始化把已加载的模型状态清空。
        if getattr(self, "_inited", False):
            return
        self._inited = True
        self._model = None
        self._model_name = None
        self._model_loaded = False
        self._load_lock = threading.Lock()

    # ---------- embedding 后端 ----------
    def _try_load_model(self):
        """尝试加载 sentence-transformers 模型。成功返回 True。"""
        if self._model_loaded:
            return True
        with self._load_lock:
            if self._model_loaded:
                return True
            try:
                from sentence_transformers import SentenceTransformer
                # 中文语义向量模型（768 维）。
                # 优先走国内镜像下载；已缓存时用 local_files_only 直接本地加载，避免联网。
                os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
                name = "shibing624/text2vec-base-chinese"
                try:
                    self._model = SentenceTransformer(
                        name, local_files_only=True
                    )
                except Exception:
                    # 本地无缓存，尝试联网下载
                    self._model = SentenceTransformer(name)
                self._model_name = name
                self._model_loaded = True
                logger.info(f"语义向量模型已加载：{name}")
                return True
            except Exception as e:
                logger.warning(f"语义向量模型加载失败，降级到 TF-IDF：{e}")
                self._model_loaded = False
                return False

    @property
    def available(self) -> bool:
        """语义向量是否可用。"""
        return self._try_load_model()

    def encode(self, texts):
        """将文本列表编码为向量矩阵。返回 (np.ndarray, backend_name)。"""
        if self._try_load_model():
            vecs = self._model.encode(texts, normalize_embeddings=True)
            return np.asarray(vecs, dtype="float32"), "sentence-transformers"
        # 降级：返回 None，由调用方用 TF-IDF 词向量替代
        return None, "tfidf-fallback"

    # ---------- 文献向量缓存 ----------
    def load_cached_vectors(self):
        """从磁盘加载缓存的文献语义向量，无缓存返回 None。"""
        if os.path.exists(_VEC_CACHE):
            try:
                data = np.load(_VEC_CACHE)
                return data["vectors"]
            except Exception as e:
                logger.warning(f"读取向量缓存失败：{e}")
        return None

    def save_vectors(self, vecs):
        """将文献语义向量缓存到磁盘。"""
        try:
            np.savez_compressed(_VEC_CACHE, vectors=vecs)
            logger.info(f"语义向量已缓存到 {_VEC_CACHE}")
        except Exception as e:
            logger.warning(f"保存向量缓存失败：{e}")


# 全局单例：全系统统一使用这一个实例，保证模型只加载一次
vector_service = VectorSearchService()
