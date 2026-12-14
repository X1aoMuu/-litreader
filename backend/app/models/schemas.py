"""Pydantic 数据模型：接口请求与响应。"""
from pydantic import BaseModel, Field
from typing import List, Optional


class DocOut(BaseModel):
    """文献结果条目。"""
    id: int
    title: str
    abstract: str
    keywords: Optional[str] = None
    category: Optional[str] = None
    source: Optional[str] = None
    publish_year: Optional[int] = None
    score: Optional[float] = None  # 相似度/相关度得分


class DocDetailOut(BaseModel):
    """文献详情：完整元信息 + 关键词列表 + 相似文献。"""
    document: DocOut
    keyword_list: List[str] = []
    abstract_len: int = 0
    related: List[DocOut] = []


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="检索词")
    top_k: int = Field(10, ge=1, le=50, description="返回条数")
    mode: str = Field("hybrid", description="检索模式：keyword / semantic / hybrid")


class SearchResponse(BaseModel):
    results: List[DocOut]
    elapsed_ms: float
    total: int


class KeywordRequest(BaseModel):
    text: str = Field(..., min_length=1, description="待提取关键词的文本")
    method: str = Field("tfidf", description="提取方法：tfidf / textrank / both")
    top_k: int = Field(8, ge=1, le=30)


class KeywordItem(BaseModel):
    word: str
    weight: float


class KeywordResponse(BaseModel):
    keywords: List[KeywordItem]
    method: str
    elapsed_ms: float


class SummaryRequest(BaseModel):
    text: str = Field(..., min_length=1, description="待摘要的文本")
    method: str = Field("textrank", description="摘要方法：textrank / lsa / abstractive")
    num_sentences: int = Field(3, ge=1, le=10)


class SummaryResponse(BaseModel):
    summary: str
    sentences: List[str]
    method: str
    elapsed_ms: float


class RecommendRequest(BaseModel):
    doc_id: int = Field(..., description="基准文献 ID")
    top_k: int = Field(5, ge=1, le=20)


class RecommendResponse(BaseModel):
    source_doc: DocOut
    results: List[DocOut]
    elapsed_ms: float


# ---- 用户认证 ----
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=32, description="用户名")
    password: str = Field(..., min_length=6, max_length=64, description="密码")
    nickname: str = Field("", max_length=32, description="昵称")


class LoginRequest(BaseModel):
    username: str = Field(..., description="用户名")
    password: str = Field(..., description="密码")


class UserOut(BaseModel):
    id: int
    username: str
    nickname: str = ""
    token: Optional[str] = None


# ---- 智能问答（RAG）----
class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500, description="用户问题")
    top_k: int = Field(3, ge=1, le=8, description="召回的知识块数量")


class Citation(BaseModel):
    """回答引用的知识来源。"""
    source_type: str                    # paper（文献库）/ entry（人工条目）
    ref_id: int
    title: str
    snippet: str = ""
    score: float = 0.0
    category: Optional[str] = None
    publish_year: Optional[int] = None


class AskResponse(BaseModel):
    answer: str
    citations: List[Citation] = []
    mode: str = "extractive"            # generative / extractive / no-context
    model: str = "-"
    used_chunks: int = 0
    elapsed_ms: float = 0
    has_llm_key: bool = False


class KbEntryIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=200, description="条目标题")
    content: str = Field(..., min_length=5, max_length=8000, description="条目正文")
    tags: str = Field("", max_length=200, description="标签，分号分隔")


class KbEntryOut(BaseModel):
    id: int
    title: str
    content: str
    tags: str = ""
    created_by: str = ""
    created_at: Optional[str] = None
    content_len: Optional[int] = None


class KbListResponse(BaseModel):
    total: int
    entries: List[KbEntryOut]


class KbStatsResponse(BaseModel):
    paper_count: int
    entry_count: int
    chunk_count: int
    qa_count: int = 0
    semantic_ready: bool = False


class QaHistoryItem(BaseModel):
    id: int
    question: str
    answer: str = ""
    mode: str = ""
    elapsed_ms: float = 0
    created_at: Optional[str] = None
