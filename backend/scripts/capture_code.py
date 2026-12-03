"""将核心源码文件渲染为带行号的高清代码截图。

用法：python scripts/capture_code.py
产出：litreader/report_shots/code/ 目录下的代码截图 PNG。
"""
import os

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # backend/
APP_DIR = os.path.join(BASE_DIR, "app")
OUT_DIR = os.path.join(os.path.dirname(BASE_DIR), "report_shots", "code")
os.makedirs(OUT_DIR, exist_ok=True)

# 需要截图的文件（文件名 -> 输出名）
FILES = [
    ("app/services/preprocess.py", "code_preprocess.py.png"),
    ("app/services/index_service.py", "code_index_service.py.png"),
    ("app/services/vector_service.py", "code_vector_service.py.png"),
    ("app/services/summarizer.py", "code_summarizer.py.png"),
    ("app/services/llm_summary.py", "code_llm_summary.py.png"),
    ("app/services/auth_service.py", "code_auth_service.py.png"),
    ("app/api/routes.py", "code_routes.py.png"),
    ("app/api/auth.py", "code_auth.py.png"),
    ("app/core/database.py", "code_database.py.png"),
]

# 字体：优先微软雅黑（含中文），保证中文注释正常渲染
FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyh.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/cour.ttf",
]


def find_font():
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def render_code(path, out_name):
    with open(path, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()

    font_path = find_font()
    font_size = 16
    font = ImageFont.truetype(font_path, font_size) if font_path else ImageFont.load_default()

    # 计算尺寸
    max_line = max(lines, key=len) if lines else ""
    # 估算字符宽度
    sample = font.getbbox("M")
    char_w = sample[2] - sample[0]
    line_h = font_size + 8
    gutter_w = 60  # 行号栏宽度
    code_w = max(len(max_line) * char_w + 40, 300)
    width = gutter_w + code_w
    height = len(lines) * line_h + 30

    # 背景
    img = Image.new("RGB", (width, height), "#1e1e1e")
    draw = ImageDraw.Draw(img)

    # 行号栏背景
    draw.rectangle([0, 0, gutter_w, height], fill="#252526")

    y = 15
    for i, line in enumerate(lines, 1):
        # 行号
        draw.text((10, y), str(i), font=font, fill="#6e7681")
        # 代码（替换 tab 为 4 空格）
        code = line.replace("\t", "    ")
        draw.text((gutter_w + 15, y), code, font=font, fill="#d4d4d4")
        y += line_h

    out_path = os.path.join(OUT_DIR, out_name)
    img.save(out_path)
    print(f"已保存: {out_path} ({len(lines)} 行)")


def main():
    for rel, out in FILES:
        path = os.path.join(BASE_DIR, rel)
        path = os.path.normpath(path)
        if not os.path.exists(path):
            print(f"跳过（不存在）: {path}")
            continue
        render_code(path, out)
    print("\n代码截图完成！")


if __name__ == "__main__":
    main()
