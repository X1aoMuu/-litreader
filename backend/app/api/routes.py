"""API 路由：检索、关键词、摘要、推荐四大核心功能。"""
import time

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import (
    SearchRequest, SearchResponse,
    KeywordRequest, KeywordResponse, KeywordItem,
    SummaryRequest, SummaryResponse,
    RecommendRequest, RecommendResponse,
    DocDetailOut,
)
from app.services.index_service import index_service
from app.services.summarizer import generate_summary
from app.services.llm_summary import generate_abstractive_summary

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    """文献语义检索。"""
    start = time.time()
    results = index_service.search(req.query, req.top_k, req.mode)
    elapsed = (time.time() - start) * 1000
    return SearchResponse(results=results, elapsed_ms=round(elapsed, 2), total=len(results))


@router.post("/keywords", response_model=KeywordResponse)
def keywords(req: KeywordRequest):
    """关键词提取。method 支持 tfidf / textrank / both。"""
    start = time.time()
    if req.method == "both":
        items = index_service.extract_keywords(req.text, "tfidf", req.top_k)
        items2 = index_service.extract_keywords(req.text, "textrank", req.top_k)
        # 合并去重，优先 tfidf 顺序
        seen = {w for w, _ in items}
        for w, s in items2:
            if w not in seen:
                items.append((w, s))
                seen.add(w)
        items = items[:req.top_k]
    else:
        items = index_service.extract_keywords(req.text, req.method, req.top_k)
    elapsed = (time.time() - start) * 1000
    kw = [KeywordItem(word=w, weight=s) for w, s in items]
    return KeywordResponse(keywords=kw, method=req.method, elapsed_ms=round(elapsed, 2))


@router.post("/summary", response_model=SummaryResponse)
def summary(req: SummaryRequest):
    """文献摘要生成。支持抽取式（textrank/lsa）与生成式（abstractive）。"""
    start = time.time()
    if req.method == "abstractive":
        # 生成式摘要：优先大模型 API，无 key 或失败时降级抽取式
        gen_text = generate_abstractive_summary(req.text)
        if gen_text:
            elapsed = (time.time() - start) * 1000
            return SummaryResponse(
                summary=gen_text, sentences=[gen_text],
                method="abstractive", elapsed_ms=round(elapsed, 2)
            )
        # 降级为 textrank
        text, sentences = generate_summary(req.text, "textrank", req.num_sentences)
        elapsed = (time.time() - start) * 1000
        return SummaryResponse(
            summary=text, sentences=sentences, method="abstractive(fallback)",
            elapsed_ms=round(elapsed, 2)
        )
    text, sentences = generate_summary(req.text, req.method, req.num_sentences)
    elapsed = (time.time() - start) * 1000
    return SummaryResponse(
        summary=text, sentences=sentences, method=req.method, elapsed_ms=round(elapsed, 2)
    )


@router.post("/recommend", response_model=RecommendResponse)
def recommend(req: RecommendRequest):
    """相关文献推荐。"""
    start = time.time()
    source, results = index_service.recommend(req.doc_id, req.top_k)
    if source is None:
        raise HTTPException(status_code=404, detail=f"文献 ID {req.doc_id} 不存在")
    elapsed = (time.time() - start) * 1000
    return RecommendResponse(
        source_doc=source, results=results, elapsed_ms=round(elapsed, 2)
    )


@router.get("/documents")
def list_documents(limit: int = 20, offset: int = 0):
    """列出文献（供前端浏览与测试）。"""
    index_service.ensure_loaded()
    docs = index_service.docs[offset: offset + limit]
    return {"total": len(index_service.docs), "documents": docs}


@router.get("/documents/{doc_id}", response_model=DocDetailOut)
def get_document(doc_id: int, related_k: int = Query(5, ge=0, le=20)):
    """单篇文献详情：完整元信息 + 关键词列表 + 相似文献推荐。"""
    doc = index_service.get(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"文献 ID {doc_id} 不存在")
    _, related = index_service.recommend(doc_id, related_k)
    keywords = [k for k in (doc.get("keywords") or "").replace("，", ";").split(";") if k.strip()]
    return DocDetailOut(
        document=doc,
        keyword_list=keywords,
        abstract_len=len(doc.get("abstract") or ""),
        related=related,
    )
