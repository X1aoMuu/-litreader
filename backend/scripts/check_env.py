"""环境自检：Python 依赖、MySQL 连接、语料与模型缓存。

用法（在 backend 目录下）：
    python scripts/check_env.py

启动脚本 start.bat 也会在启动前调用它，用于提前发现"MySQL 没开"这类问题。
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

OK, BAD = "[OK]  ", "[FAIL]"


def check_python():
    print(f"{OK} Python {sys.version.split()[0]}  ({sys.executable})")


def check_packages():
    mods = ["fastapi", "uvicorn", "sklearn", "jieba", "numpy", "pymysql"]
    missing = []
    for m in mods:
        try:
            __import__(m)
        except Exception:
            missing.append(m)
    if missing:
        print(f"{BAD} 缺少依赖：{', '.join(missing)}")
        return False
    print(f"{OK} 依赖齐全：{', '.join(mods)}")
    return True


def check_mysql():
    from app.core.config import DB_CONFIG
    try:
        import pymysql
        conn = pymysql.connect(**DB_CONFIG, connect_timeout=3)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM documents")
        docs = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM users")
        users = cur.fetchone()[0]
        conn.close()
        print(f"{OK} MySQL {DB_CONFIG['user']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}"
              f"/{DB_CONFIG['database']}  文献 {docs} 篇，用户 {users} 个")
        return True
    except Exception as e:
        print(f"{BAD} MySQL 连接失败：{e}")
        print("       → 请确认 MySQL 服务已启动，且 config.py 中的密码正确")
        return False


def check_corpus():
    from app.core.config import DATA_DIR
    files = ["papers.csv", "stopwords.txt", "doc_vectors.npz"]
    for f in files:
        p = os.path.join(DATA_DIR, f)
        size = f"{os.path.getsize(p) / 1024:.0f} KB" if os.path.exists(p) else "缺失"
        print(f"{OK if os.path.exists(p) else BAD} data/{f}  {size}")


def check_model():
    try:
        import warnings
        warnings.filterwarnings("ignore")
        from sentence_transformers import SentenceTransformer
        name = "shibing624/text2vec-base-chinese"
        st = SentenceTransformer(name, local_files_only=True)
        get_dim = getattr(st, "get_embedding_dimension", None) or st.get_sentence_embedding_dimension
        dim = get_dim()
        print(f"{OK} 句向量模型 {name} 已就绪（{dim} 维）")
    except Exception as e:
        print(f"[WARN] 句向量模型不可用（{type(e).__name__}），语义检索将降级为 TF-IDF")


def ensure_demo_users():
    """确保演示账号存在，方便验收时直接登录。"""
    try:
        from app.services import auth_service
        created = []
        for username, password, nickname in [("demo", "123456", "演示账号"),
                                             ("testuser", "123456", "测试用户")]:
            try:
                auth_service.register(username, password, nickname)
                created.append(username)
            except ValueError:
                pass  # 已存在
        if created:
            print(f"{OK} 已创建演示账号：{', '.join(created)}（密码 123456）")
        else:
            print(f"{OK} 演示账号就绪：demo / testuser（密码 123456）")
        return True
    except Exception as e:
        print(f"[WARN] 演示账号初始化失败：{e}")
        return False


if __name__ == "__main__":
    ok = True
    check_python()
    ok &= check_packages()
    ok &= check_mysql()
    ensure_demo_users()
    check_corpus()
    check_model()
    print()
    print("环境自检通过，可以启动服务。" if ok else "环境存在问题，请按上面的提示修复。")
    sys.exit(0 if ok else 1)
