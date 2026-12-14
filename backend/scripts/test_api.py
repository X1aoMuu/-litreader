"""系统测试脚本：对核心功能与辅助功能进行正常、异常、边界输入测试。

用法：python scripts/test_api.py
前置：后端服务已启动（智能问答版为 127.0.0.1:8001）
"""
import json
import os
import sys
import time
import urllib.request

# 保证能 import 到 app 包（脚本在 backend/scripts 下运行）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = "http://127.0.0.1:8001/api"


def post(path, payload, token=None):
    """发送 POST 请求。"""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def get(path, token=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(BASE + path, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def report(name, status, detail):
    mark = "✓ PASS" if status else "✗ FAIL"
    print(f"[{mark}] {name}  -> {detail}")


def cleanup_test_user(uname):
    """删除自测账号及其 token，保持数据库整洁（验收时用户列表干净）。"""
    try:
        import pymysql

        from app.core.config import DB_CONFIG

        c = pymysql.connect(**DB_CONFIG)
        cur = c.cursor()
        cur.execute(
            "DELETE FROM auth_tokens WHERE user_id IN "
            "(SELECT id FROM users WHERE username=%s)",
            (uname,),
        )
        cur.execute("DELETE FROM users WHERE username=%s", (uname,))
        c.commit()
        c.close()
    except Exception as e:
        print(f"      （提示：自测账号清理失败，可手动忽略：{e}）")


def main():
    print("=" * 60)
    print("智能文献阅读助手 - 系统测试")
    print("=" * 60)

    # ============ 0. 登录注册 ============
    print("\n【0. 登录注册（辅助功能）】")
    uname = "__selftest__"
    cleanup_test_user(uname)  # 先清掉上次残留
    s, r = post("/auth/register", {"username": uname, "password": "123456", "nickname": "测试"})
    report("正常-注册", s == 200 and r.get("id"), f"注册用户 {uname}")

    s, r = post("/auth/register", {"username": uname, "password": "123456"})
    report("异常-重复注册", s == 400, f"HTTP {s}（用户名已存在）")

    s, r = post("/auth/register", {"username": "ab", "password": "123"})
    report("边界-短用户名/短密码", s == 422, f"HTTP {s}（参数校验拦截）")

    s, r = post("/auth/login", {"username": uname, "password": "123456"})
    token = r.get("token", "")
    report("正常-登录", s == 200 and token, "获取 token 成功")

    s, r = post("/auth/login", {"username": uname, "password": "wrong"})
    report("异常-错误密码", s == 401, f"HTTP {s}（用户名或密码错误）")

    s, r = get("/auth/me", token=token)
    report("正常-token校验", s == 200 and r.get("username") == uname, f"当前用户 {r.get('username')}")

    s, r = get("/auth/me")
    report("异常-无token访问", s == 401, f"HTTP {s}（未登录拦截）")

    s, r = post("/auth/logout", {}, token=token)
    report("正常-注销", s == 200, "退出登录成功")

    s, r = get("/auth/me", token=token)
    report("异常-注销后token失效", s == 401, f"HTTP {s}（token已失效）")

    # ============ 1. 文献检索 ============
    print("\n【1. 文献语义检索】")
    s, r = post("/search", {"query": "深度学习 图像分类", "top_k": 5, "mode": "hybrid"})
    report("正常-混合检索", s == 200 and r["total"] > 0, f"返回 {r.get('total', 0)} 条, 耗时 {r.get('elapsed_ms')}ms")
    if s == 200 and r["total"] > 0:
        print(f"       Top1: {r['results'][0]['title']} (得分 {r['results'][0]['score']})")

    for m in ["keyword", "semantic"]:
        s, r = post("/search", {"query": "机器翻译", "top_k": 3, "mode": m})
        report(f"正常-{m}模式", s == 200 and r["total"] > 0, f"返回 {r.get('total', 0)} 条")

    # 语义检索跨词匹配验证
    s, r = post("/search", {"query": "把中文翻译成英文的自动化技术", "top_k": 3, "mode": "semantic"})
    if s == 200 and r["total"] > 0:
        top = r["results"][0]["title"]
        hit = "翻译" in top
        report("语义-跨词泛化", hit, f"Top1: {top}")

    s, r = post("/search", {"query": "", "top_k": 5, "mode": "hybrid"})
    report("异常-空查询", s == 422, f"HTTP {s}（参数校验拦截）")

    s, r = post("/search", {"query": "深度学习", "top_k": 100, "mode": "hybrid"})
    report("边界-top_k=100", s == 422, f"HTTP {s}（超出 1-50 范围拦截）")

    # 边界输入：无匹配词（语义检索下仍会返回低相关度结果，这是语义检索的正常行为）
    s, r = post("/search", {"query": "zzzzzz", "top_k": 5, "mode": "hybrid"})
    low_score = all(x["score"] < 0.3 for x in r.get("results", [])) if s == 200 else False
    report("边界-无匹配词(低相关度)", s == 200 and low_score, f"返回 {r.get('total', 0)} 条（得分均 <0.3，属低相关）")

    # ============ 2. 关键词提取 ============
    print("\n【2. 关键词提取】")
    text = "随着深度学习技术的快速发展，卷积神经网络在图像分类任务中取得了显著进展。本文提出一种改进的残差网络结构，通过引入注意力机制增强特征表达能力。"
    s, r = post("/keywords", {"text": text, "method": "tfidf", "top_k": 6})
    if s == 200 and r["keywords"]:
        kw = [k["word"] for k in r["keywords"]]
        report("正常-TFIDF", True, f"提取 {len(kw)} 个: {kw}")
    else:
        report("正常-TFIDF", False, f"HTTP {s}")

    s, r = post("/keywords", {"text": text, "method": "textrank", "top_k": 6})
    if s == 200 and r["keywords"]:
        kw = [k["word"] for k in r["keywords"]]
        report("正常-TextRank", True, f"提取 {len(kw)} 个: {kw}")
    else:
        report("正常-TextRank", False, f"HTTP {s}")

    s, r = post("/keywords", {"text": "", "method": "tfidf", "top_k": 6})
    report("异常-空文本", s == 422, f"HTTP {s}")

    s, r = post("/keywords", {"text": "你好", "method": "tfidf", "top_k": 6})
    report("边界-极短文本", s == 200, f"HTTP {s}（返回 {len(r.get('keywords', []))} 个关键词）")

    # ============ 3. 摘要生成 ============
    print("\n【3. 摘要生成】")
    long_text = ("随着深度学习技术的快速发展，卷积神经网络在图像分类任务中取得了显著进展。"
                 "本文提出一种改进的残差网络结构，通过引入注意力机制增强特征表达能力，并在多个公开数据集上进行实验验证。"
                 "实验结果表明，该方法在 ImageNet 数据集上的分类准确率达到 92.5%，优于传统方法。"
                 "本文还分析了不同网络深度对分类性能的影响，为图像分类任务提供了新的解决思路。")
    s, r = post("/summary", {"text": long_text, "method": "textrank", "num_sentences": 3})
    if s == 200 and r["summary"]:
        report("正常-TextRank摘要", True, f"生成 {len(r['sentences'])} 句摘要")
        print(f"       摘要: {r['summary'][:60]}...")
    else:
        report("正常-TextRank摘要", False, f"HTTP {s}")

    s, r = post("/summary", {"text": long_text, "method": "lsa", "num_sentences": 3})
    report("正常-LSA摘要", s == 200 and r["summary"], f"HTTP {s}")

    # 生成式摘要（无 API key 时降级抽取式，仍应返回成功）
    s, r = post("/summary", {"text": long_text, "method": "abstractive", "num_sentences": 3})
    if s == 200 and r["summary"]:
        m = r.get("method", "")
        report("正常-生成式摘要", True, f"方法 {m}，摘要: {r['summary'][:40]}...")
    else:
        report("正常-生成式摘要", False, f"HTTP {s}")

    s, r = post("/summary", {"text": "", "method": "textrank", "num_sentences": 3})
    report("异常-空文本", s == 422, f"HTTP {s}")

    s, r = post("/summary", {"text": "这是一句话。这是第二句话。", "method": "textrank", "num_sentences": 10})
    report("边界-句数超原文", s == 200, f"HTTP {s}（返回 {len(r.get('sentences', []))} 句）")

    # ============ 4. 文献推荐 ============
    print("\n【4. 文献推荐】")
    s, r = post("/recommend", {"doc_id": 1, "top_k": 5})
    if s == 200 and r["results"]:
        report("正常-推荐", True, f"为《{r['source_doc']['title'][:20]}...》推荐 {len(r['results'])} 篇")
        if r["results"]:
            print(f"       Top1 相似度: {r['results'][0]['score']}")
    else:
        report("正常-推荐", False, f"HTTP {s}")

    s, r = post("/recommend", {"doc_id": 99999, "top_k": 5})
    report("异常-不存在文献", s == 404, f"HTTP {s}（返回 404）")

    s, r = post("/recommend", {"doc_id": 1, "top_k": 1})
    report("边界-top_k=1", s == 200 and len(r.get("results", [])) == 1, f"返回 {len(r.get('results', []))} 篇")

    # ============ 5. 文献详情 ============
    print("\n【5. 文献详情（检索结果点开查看）】")
    s, r = get("/documents/1")
    ok = s == 200 and r.get("document", {}).get("title")
    report("正常-查看详情", ok, f"《{r.get('document', {}).get('title', '')[:24]}》")
    if ok:
        kw = r.get("keyword_list", [])
        print(f"       关键词 {len(kw)} 个: {kw}｜摘要 {r.get('abstract_len')} 字｜相似文献 {len(r.get('related', []))} 篇")

    s, r = get("/documents/1?related_k=1")
    report("边界-只带 1 篇相似文献", s == 200 and len(r.get("related", [])) == 1,
           f"返回 {len(r.get('related', []))} 篇")

    s, r = get("/documents/1?related_k=0")
    report("边界-相似文献数=0", s == 200 and len(r.get("related", [])) == 0, f"HTTP {s}（返回 0 篇）")

    s, r = get("/documents/99999")
    report("异常-详情查不存在的文献", s == 404, f"HTTP {s}（返回 404）")

    cleanup_test_user(uname)  # 清理自测账号，保持数据库整洁

    print("\n" + "=" * 60)
    print("测试完成")


if __name__ == "__main__":
    main()
