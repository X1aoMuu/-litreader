"""按行号区间渲染核心代码片段截图（用于项目报告插图）。

整文件截图过高，直接插入 Word 会占据整页，因此按功能函数截取 20~30 行片段。
用法：python scripts/capture_code_excerpts.py
产出：report_shots/code/excerpt/*.png
"""
import os

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(os.path.dirname(BASE_DIR), "report_shots", "code", "excerpt")
os.makedirs(OUT_DIR, exist_ok=True)

# (源文件, 起始行, 结束行, 输出名)
EXCERPTS = [
    ("app/core/database.py", 11, 33, "db_init.png"),
    ("app/services/preprocess.py", 88, 114, "preprocess_pos.png"),
    ("app/services/vector_service.py", 48, 77, "vector_load.png"),
    ("app/services/index_service.py", 97, 123, "search_hybrid.png"),
    ("app/services/index_service.py", 195, 213, "tfidf_words.png"),
    ("app/services/summarizer.py", 18, 45, "textrank_summary.png"),
    ("app/services/auth_service.py", 19, 37, "hash_password.png"),
    ("app/api/routes.py", 25, 50, "route_search.png"),
    ("app/api/auth.py", 27, 45, "auth_login.png"),
]

FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/cour.ttf",
]


def find_font():
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def render(path, start, end, out_name):
    with open(path, "r", encoding="utf-8") as f:
        all_lines = f.read().splitlines()
    lines = all_lines[start - 1:end]

    font_path = find_font()
    size = 15
    font = ImageFont.truetype(font_path, size)
    char_w = font.getbbox("M")[2] - font.getbbox("M")[0]
    line_h = size + 8
    gutter = 58

    max_len = max((len(l.expandtabs(4)) for l in lines), default=40)
    code_w = min(max_len, 96) * char_w + 40
    width = gutter + code_w
    height = len(lines) * line_h + 26

    img = Image.new("RGB", (width, height), "#1e1e1e")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, gutter, height], fill="#252526")

    y = 13
    for offset, line in enumerate(lines):
        d.text((10, y), str(start + offset), font=font, fill="#6e7681")
        d.text((gutter + 14, y), line.expandtabs(4)[:96], font=font, fill="#d4d4d4")
        y += line_h

    out = os.path.join(OUT_DIR, out_name)
    img.save(out)
    print(f"已保存 {out_name}  ({len(lines)} 行, {width}x{height})")


if __name__ == "__main__":
    for rel, s, e, name in EXCERPTS:
        p = os.path.normpath(os.path.join(BASE_DIR, rel))
        render(p, s, e, name)
    print("代码片段截图完成")
