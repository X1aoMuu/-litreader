"""智能问答与知识库管理路由。

- POST /api/qa/ask      知识库问答（RAG）
- GET  /api/qa/history  最近问答记录
- GET  /api/kb          知识条目的分页列表
- POST /api/kb          新增知识条目
- DELETE /api/kb/{id}   删除知识条目
- POST /api/kb/rebuild  重建知识库索引
- GET  /api/kb/stats    知识库概览
"""
import pymysql.cursors
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.auth import require_user
from app.core.database import get_connection
from app.models.schemas import (
    AskRequest, AskResponse,
    KbEntryIn, KbEntryOut, KbListResponse, KbStatsResponse,
    QaHistoryItem,
)
from app.services.kb_service import kb_service
from app.services.qa_service import ask as qa_ask

qa_router = APIRouter(tags=["智能问答"])
kb_router = APIRouter(tags=["知识库"])


# ---------- 问答 ----------
@qa_router.post("/ask", response_model=AskResponse)
def ask(req: AskRequest, user: dict = Depends(require_user)):
    """基于知识库回答问题：先语义检索，再生成/抽取作答，返回答案与引用来源。"""
    return AskResponse(**qa_ask(req.question, req.top_k, user.get("username", "")))


@qa_router.get("/history", response_model=list[QaHistoryItem])
def history(limit: int = Query(10, ge=1, le=50), user: dict = Depends(require_user)):
    """当前用户最近的问答记录，用于前端展示。"""
    conn = get_connection()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                "SELECT id, question, answer, mode, elapsed_ms, created_at "
                "FROM qa_history WHERE created_by=%s ORDER BY id DESC LIMIT %s",
                (user.get("username", ""), limit),
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    for r in rows:
        if r.get("created_at") is not None:
            r["created_at"] = r["created_at"].strftime("%m-%d %H:%M")
        r["elapsed_ms"] = float(r.get("elapsed_ms") or 0)
    return rows


# ---------- 知识库 ----------
@kb_router.get("", response_model=KbListResponse)
def list_kb(
    keyword: str = Query("", description="按标题/内容/标签过滤"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: dict = Depends(require_user),
):
    """知识条目列表（不含自动同步的文献，文献在文献库中管理）。"""
    total, rows = kb_service.list_entries(keyword, limit, offset)
    return KbListResponse(total=total, entries=[KbEntryOut(**r) for r in rows])


@kb_router.post("", response_model=KbEntryOut)
def create_kb(req: KbEntryIn, user: dict = Depends(require_user)):
    """新增一条知识条目，立即进入知识库索引。"""
    try:
        entry_id = kb_service.add_entry(
            req.title, req.content, req.tags, user.get("username", "")
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    total, rows = kb_service.list_entries(req.title, 1, 0)
    entry = next((r for r in rows if r["id"] == entry_id), None)
    if entry:
        return KbEntryOut(**entry)
    return KbEntryOut(id=entry_id, title=req.title, content=req.content, tags=req.tags)


@kb_router.delete("/{entry_id}")
def delete_kb(entry_id: int, user: dict = Depends(require_user)):
    """删除知识条目。"""
    if not kb_service.delete_entry(entry_id):
        raise HTTPException(status_code=404, detail=f"知识条目 {entry_id} 不存在")
    return {"message": "已删除", "id": entry_id}


@kb_router.post("/rebuild")
def rebuild_kb(user: dict = Depends(require_user)):
    """强制重建知识库索引（文献与条目有批量变动时使用）。"""
    kb_service.ensure_index(force=True)
    stats = kb_service.stats()
    return {"message": "知识库索引已重建", **stats}


@kb_router.get("/stats", response_model=KbStatsResponse)
def kb_stats(user: dict = Depends(require_user)):
    """知识库概览：文献数、条目数、知识块数、向量是否就绪。"""
    return KbStatsResponse(**kb_service.stats())
