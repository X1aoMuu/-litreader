"""数据库连接与初始化工具（基于 PyMySQL）。"""
import pymysql
from app.core.config import DB_CONFIG


def get_connection():
    """获取一个数据库连接。"""
    return pymysql.connect(**DB_CONFIG)


def init_database():
    """创建数据库（若不存在）及所需数据表。"""
    # 先不指定 database，连接到 MySQL 服务器以创建库
    conn = pymysql.connect(
        host=DB_CONFIG["host"],
        port=DB_CONFIG["port"],
        user=DB_CONFIG["user"],
        password=DB_CONFIG["password"],
        charset=DB_CONFIG["charset"],
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{DB_CONFIG['database']}` "
                f"DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
            )
        conn.commit()
    finally:
        conn.close()

    # 连接到目标库，建表
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # 文献表
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(512) NOT NULL COMMENT '文献标题',
                    abstract TEXT COMMENT '文献摘要',
                    keywords VARCHAR(512) COMMENT '原始关键词',
                    category VARCHAR(128) COMMENT '学科/主题分类',
                    source VARCHAR(128) COMMENT '数据来源',
                    publish_year INT COMMENT '发表年份',
                    UNIQUE KEY uk_title (title(255))
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """
            )
            # 检索/推荐行为日志（可用于命中率统计）
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS query_log (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    query_text VARCHAR(512) NOT NULL,
                    top_k INT DEFAULT 10,
                    result_ids VARCHAR(2048),
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """
            )
            # 用户表（登录注册）
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(64) NOT NULL COMMENT '用户名',
                    password_hash VARCHAR(128) NOT NULL COMMENT '密码哈希',
                    nickname VARCHAR(64) DEFAULT '' COMMENT '昵称',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uk_username (username)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """
            )
            # 登录会话 token 表
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS auth_tokens (
                    token VARCHAR(64) PRIMARY KEY COMMENT '会话token',
                    user_id INT NOT NULL COMMENT '用户ID',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    expires_at DATETIME NOT NULL COMMENT '过期时间',
                    KEY idx_user (user_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """
            )
            # 知识库条目表（智能问答的知识来源之一，另一来源是 documents）
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS kb_entries (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(512) NOT NULL COMMENT '条目标题',
                    content TEXT NOT NULL COMMENT '条目正文',
                    tags VARCHAR(256) DEFAULT '' COMMENT '标签，分号分隔',
                    source VARCHAR(64) DEFAULT 'manual' COMMENT '来源标记',
                    created_by VARCHAR(64) DEFAULT '' COMMENT '创建人',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uk_kb_title (title(255))
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """
            )
            # 问答历史表（用于前端展示最近提问、统计问答量）
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS qa_history (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    question VARCHAR(1024) NOT NULL,
                    answer TEXT,
                    citations VARCHAR(2048) COMMENT '引用来源：doc:12;kb:3',
                    mode VARCHAR(32) COMMENT 'generative / extractive / no-context',
                    elapsed_ms FLOAT DEFAULT 0,
                    created_by VARCHAR(64) DEFAULT '',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """
            )
        conn.commit()
    finally:
        conn.close()


def ensure_documents_seeded():
    """库里没有文献时，自动从 data/papers.csv 导入。

    这样把项目复制到另一台机器（或改库名重建）后，启动即可用，
    不需要再手动执行 scripts/import_data.py。返回本次导入条数。
    """
    import csv
    import os

    from app.core.config import DATA_DIR

    csv_path = os.path.join(DATA_DIR, "papers.csv")
    if not os.path.exists(csv_path):
        return 0
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM documents")
            if cur.fetchone()[0] > 0:
                return 0
            imported = 0
            with open(csv_path, "r", encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    cur.execute(
                        """
                        INSERT INTO documents (title, abstract, keywords, category, publish_year)
                        VALUES (%s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE abstract=VALUES(abstract),
                            keywords=VALUES(keywords), category=VALUES(category),
                            publish_year=VALUES(publish_year);
                        """,
                        (
                            row["title"].strip(),
                            row["abstract"].strip(),
                            row["keywords"].strip(),
                            row["category"].strip(),
                            int(row["publish_year"].strip()),
                        ),
                    )
                    imported += 1
            conn.commit()
            return imported
    finally:
        conn.close()
