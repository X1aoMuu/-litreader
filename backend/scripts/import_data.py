"""将示例文献数据导入 MySQL。

用法：python -m scripts.import_data
"""
import csv
import os
import sys

# 确保能导入 app 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import get_connection, init_database  # noqa: E402

CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "papers.csv")


def import_data():
    init_database()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            with open(CSV_PATH, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                count = 0
                for row in reader:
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
                    count += 1
            conn.commit()
        print(f"成功导入 {count} 条文献")
    finally:
        conn.close()


if __name__ == "__main__":
    import_data()
