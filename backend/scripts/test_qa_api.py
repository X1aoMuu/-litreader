"""智能问答 + 知识库 测试脚本。

覆盖：问答正常/异常/边界、知识库增删查、知识库变更后问答立即生效。
用法：python scripts/test_qa_api.py
前置：后端服务已启动（127.0.0.1:8001），MySQL 可用
"""
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = "http://127.0.0.1:8001/api"
TEST_TITLE = "__qa_test__ 向量检索的召回率与精确率"
TEST_QUESTION = "__qa_test__ 向量检索用哪两个指标衡量效果？"

PASSED = [0]
FAILED = [0]


def req(method, path, payload=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=90) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        try:
            return e.code, json.loads(body)
        except json.JSONDecodeError:
            return e.code, {"detail": body}


def report(name, ok, detail):
    if ok:
        PASSED[0] += 1
    else:
        FAILED[0] += 1
    print(f"[{'✓ PASS' if ok else '✗ FAIL'}] {name}  -> {detail}")


def cleanup(entry_ids, token):
    """删除测试条目与测试问答记录，保持数据库整洁。"""
    try:
        import pymysql

        from app.core.config import DB_CONFIG

        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cur:
            if entry_ids:
                cur.executemany("DELETE FROM kb_entries WHERE id=%s", [(i,) for i in entry_ids])
            cur.execute("DELETE FROM qa_history WHERE question LIKE %s", ("__qa_test__%",))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"       (清理测试数据失败，可忽略：{e})")


def main():
    print("=" * 62)
    print("智能问答（RAG）+ 知识库 接口测试")
    print("=" * 62)

    # ============ 0. 登录 ============
    s, r = req("POST", "/auth/login", {"username": "demo", "password": "123456"})
    if s != 200:
        print(f"登录失败（HTTP {s}），请确认后端已启动且 demo 账号存在")
        sys.exit(1)
    token = r["token"]
    print(f"登录成功：{r['nickname'] or r['username']}\n")

    s, r = req("POST", "/qa/ask", {"question": "什么是注意力机制？", "top_k": 3})
    report("异常-未登录作答", s == 401, f"HTTP {s}（返回 401）")

    # ============ 1. 知识库问答 ============
    print("\n【1. 知识库问答】")
    s, r = req("POST", "/qa/ask", {"question": "什么是注意力机制？它解决了什么问题？", "top_k": 3}, token)
    ok = s == 200 and len(r.get("answer", "")) > 20 and len(r.get("citations", [])) > 0
    report("正常-提问并返回答案+引用", ok,
           f"HTTP {s}，模式 {r.get('mode')}，引用 {len(r.get('citations', []))} 条，"
           f"{r.get('elapsed_ms')} ms")
    if ok:
        print(f"       答案首段：{r['answer'][:70].replace(chr(10), ' ')}…")

    s, r = req("POST", "/qa/ask", {"question": "文本摘要主要有哪几类方法？", "top_k": 5}, token)
    top = r.get("citations", [{}])[0] if r.get("citations") else {}
    report("正常-召回条数生效", s == 200 and len(r.get("citations", [])) <= 5,
           f"召回 {len(r.get('citations', []))} 条，Top1《{(top.get('title') or '')[:22]}》"
           f" 相关度 {top.get('score')}")

    s, r = req("POST", "/qa/ask", {"question": "注意力机制", "top_k": 1}, token)
    report("边界-top_k=1", s == 200 and len(r.get("citations", [])) == 1,
           f"HTTP {s}，引用 {len(r.get('citations', []))} 条")

    s, r = req("POST", "/qa/ask", {"question": "注意力机制", "top_k": 8}, token)
    report("边界-top_k=8", s == 200, f"HTTP {s}，引用 {len(r.get('citations', []))} 条")

    s, r = req("POST", "/qa/ask", {"question": "", "top_k": 3}, token)
    report("异常-空问题", s == 422, f"HTTP {s}（返回 422）")

    s, r = req("POST", "/qa/ask", {"question": "注意力机制", "top_k": 99}, token)
    report("异常-top_k 超范围", s == 422, f"HTTP {s}（返回 422）")

    s, r = req("POST", "/qa/ask", {"question": "量子色动力学的渐近自由如何证明？", "top_k": 3}, token)
    ok = s == 200 and (r.get("mode") == "no-context" or "没有" in r.get("answer", ""))
    report("边界-知识库无相关内容", ok, f"HTTP {s}，模式 {r.get('mode')}")

    # ============ 2. 知识库管理 ============
    print("\n【2. 知识库管理】")
    s, r = req("GET", "/kb/stats", token=token)
    before_chunks = r.get("chunk_count", 0)
    report("正常-知识库概览", s == 200 and r.get("paper_count", 0) > 0,
           f"文献 {r.get('paper_count')} 篇 / 条目 {r.get('entry_count')} 条 / "
           f"知识块 {before_chunks} 个 / 语义索引 {'就绪' if r.get('semantic_ready') else '未就绪'}")

    payload = {
        "title": TEST_TITLE,
        "content": ("向量检索的效果通常用召回率和精确率衡量。召回率反映检出的相关文档占全部相关文档的比例，"
                    "精确率反映检出结果中真正相关的比例。二者往往此消彼长，可用 F1 值综合评估，"
                    "在 RAG 系统中还需要关注 Top-k 命中率。"),
        "tags": "向量检索;召回率;精确率",
    }
    s, r = req("POST", "/kb", payload, token)
    entry_id = r.get("id")
    report("正常-新增知识条目", s == 200 and entry_id is not None,
           f"HTTP {s}，条目 ID {entry_id}，{len(payload['content'])} 字")

    s, r = req("POST", "/kb", payload, token)
    report("异常-重复标题", s == 400, f"HTTP {s}（{r.get('detail')}）")

    s, r = req("POST", "/kb", {"title": "x", "content": "太短", "tags": ""}, token)
    report("异常-标题过短", s == 422, f"HTTP {s}（返回 422）")

    s, r = req("GET", "/kb?keyword=__qa_test__", token=token)
    hit = [e for e in r.get("entries", []) if e.get("id") == entry_id]
    report("正常-列表可检索到新条目", s == 200 and bool(hit),
           f"HTTP {s}，匹配 {len(r.get('entries', []))} 条")

    s, r = req("GET", "/kb/stats", token=token)
    report("正常-知识块随条目增加", s == 200 and r.get("chunk_count", 0) > before_chunks,
           f"知识块 {before_chunks} → {r.get('chunk_count')}")

    # ============ 3. 新知识立即生效（RAG 闭环） ============
    print("\n【3. 新增知识后问答是否立即命中】")
    s, r = req("POST", "/qa/ask", {"question": TEST_QUESTION, "top_k": 3}, token)
    cites = r.get("citations", [])
    hit_top = bool(cites) and TEST_TITLE in cites[0].get("title", "")
    report("正常-新条目成为 Top1 引用", s == 200 and hit_top,
           f"Top1《{(cites[0]['title'] if cites else '')[:28]}》相关度 {cites[0]['score'] if cites else '-'}")
    if hit_top:
        print(f"       答案首段：{r['answer'][:70].replace(chr(10), ' ')}…")

    # ============ 4. 删除与重建 ============
    print("\n【4. 删除条目与重建索引】")
    s, r = req("DELETE", f"/kb/{entry_id}", token=token)
    report("正常-删除条目", s == 200, f"HTTP {s}")

    s, r = req("DELETE", f"/kb/{entry_id}", token=token)
    report("异常-重复删除", s == 404, f"HTTP {s}（返回 404）")

    s, r = req("POST", "/qa/ask", {"question": TEST_QUESTION, "top_k": 3}, token)
    still = [c for c in r.get("citations", []) if TEST_TITLE in c.get("title", "")]
    report("正常-删除后不再命中", s == 200 and not still,
           f"仍命中 {len(still)} 条（应为 0）")

    s, r = req("POST", "/kb/rebuild", token=token)
    report("正常-重建索引", s == 200, f"HTTP {s}，知识块 {r.get('chunk_count')} 个")

    s, r = req("GET", "/qa/history?limit=5", token=token)
    report("正常-问答历史", s == 200, f"最近 {len(r) if isinstance(r, list) else 0} 条记录")

    cleanup([entry_id] if entry_id else [], token)

    print("\n" + "=" * 62)
    print(f"测试完成：通过 {PASSED[0]} 项，失败 {FAILED[0]} 项")
    print("=" * 62)
    sys.exit(0 if FAILED[0] == 0 else 1)


if __name__ == "__main__":
    main()
