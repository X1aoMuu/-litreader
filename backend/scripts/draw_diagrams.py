"""生成报告所需的两张设计图：系统总体架构图、功能分解图。"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

# 中文字体
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "PingFang SC", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

OUT_DIR = r"E:\大三上\自然语言处理\litreader\report_figs"
import os
os.makedirs(OUT_DIR, exist_ok=True)


def draw_architecture():
    """系统总体架构图：前端 -> 后端 -> NLP -> 数据库/数据。"""
    fig, ax = plt.subplots(figsize=(11, 7.5), dpi=150)
    ax.set_xlim(0, 110)
    ax.set_ylim(0, 75)
    ax.axis("off")

    def box(x, y, w, h, title, subtitle="", fc="#E6F1FB", ec="#185FA5", tc="#0C447C"):
        b = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=1.5",
                           fc=fc, ec=ec, lw=1.5)
        ax.add_patch(b)
        ax.text(x + w/2, y + h/2 + (4 if subtitle else 0), title, ha="center", va="center",
                fontsize=12, fontweight="bold", color=tc)
        if subtitle:
            ax.text(x + w/2, y + h/2 - 4, subtitle, ha="center", va="center",
                    fontsize=8.5, color="#5F5E5A")

    def arrow(p1, p2, label="", color="#888780"):
        a = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=14,
                            lw=1.5, color=color)
        ax.add_patch(a)
        if label:
            mx, my = (p1[0]+p2[0])/2, (p1[1]+p2[1])/2
            ax.text(mx+1, my+1, label, fontsize=8, color="#5F5E5A", ha="left")

    # 标题
    ax.text(55, 72, "系统总体架构图", ha="center", fontsize=15, fontweight="bold", color="#303133")

    # 前端层
    box(20, 56, 70, 10, "前端展示层（Vue 3 + Element Plus）",
        "文献检索页 · 关键词提取页 · 摘要生成页 · 文献推荐页", fc="#E6F1FB", ec="#185FA5")

    # 后端层
    box(20, 38, 70, 10, "后端服务层（FastAPI + Uvicorn）",
        "REST API 接口 · 请求参数校验 · 业务逻辑 · CORS 跨域", fc="#EAF3DE", ec="#3B6D11", tc="#27500A")

    # NLP 算法层
    box(8, 19, 32, 11, "NLP 算法层", "jieba 分词/词性 · TF-IDF\nTextRank · LSA 摘要", fc="#FAEEDA", ec="#854F0B", tc="#633806")
    box(44, 19, 32, 11, "索引与检索", "TF-IDF 向量矩阵\n余弦相似度计算", fc="#FAEEDA", ec="#854F0B", tc="#633806")
    box(80, 19, 24, 11, "数据访问层", "PyMySQL 连接\n数据读写", fc="#FAEEDA", ec="#854F0B", tc="#633806")

    # 数据层
    box(44, 4, 32, 11, "数据存储层（MySQL）", "documents 文献表\nquery_log 检索日志", fc="#FBEAF0", ec="#993556", tc="#72243E")

    # 箭头：前端<->后端
    arrow((55, 56), (55, 48), "", "#185FA5")
    arrow((55, 48), (55, 56), "", "#185FA5")
    ax.text(58, 51.5, "HTTP 请求/JSON 响应", fontsize=8, color="#5F5E5A")

    # 后端 -> NLP
    arrow((55, 38), (24, 30), "", "#3B6D11")
    arrow((55, 38), (60, 30), "", "#3B6D11")
    arrow((55, 38), (92, 30), "", "#3B6D11")
    ax.text(30, 34.5, "调用算法", fontsize=8, color="#5F5E5A")

    # NLP/数据访问 -> 数据库
    arrow((92, 19), (60, 15), "", "#993556")
    ax.text(62, 18, "SQL", fontsize=8, color="#5F5E5A")

    # 数据流向说明
    ax.text(55, 1.5, "数据流：用户输入 → 前端 → 后端接口 → NLP 算法/索引 → MySQL 查询 → 结果返回",
            ha="center", fontsize=8.5, color="#909399", style="italic")

    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "系统总体架构图.png"), bbox_inches="tight", facecolor="white")
    plt.close()
    print("已生成 系统总体架构图.png")


def draw_modules():
    """功能分解图：系统核心模块与辅助模块的层级关系。"""
    fig, ax = plt.subplots(figsize=(11, 7.5), dpi=150)
    ax.set_xlim(0, 110)
    ax.set_ylim(0, 75)
    ax.axis("off")

    def box(x, y, w, h, title, subtitle="", fc="#E6F1FB", ec="#185FA5", tc="#0C447C", fs=11):
        b = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.5,rounding_size=1.2",
                           fc=fc, ec=ec, lw=1.5)
        ax.add_patch(b)
        ax.text(x + w/2, y + h/2 + (4 if subtitle else 0), title, ha="center", va="center",
                fontsize=fs, fontweight="bold", color=tc)
        if subtitle:
            ax.text(x + w/2, y + h/2 - 4, subtitle, ha="center", va="center",
                    fontsize=8, color="#5F5E5A")

    def line(p1, p2):
        a = FancyArrowPatch(p1, p2, arrowstyle="-", lw=1.0, color="#B4B2A9")
        ax.add_patch(a)

    ax.text(55, 72, "功能分解图", ha="center", fontsize=15, fontweight="bold", color="#303133")

    # 顶层：系统
    box(35, 60, 40, 9, "智能文献阅读助手系统", "", fc="#EEEDFE", ec="#534AB7", tc="#26215C", fs=13)

    # 第二层：核心功能 + 辅助功能
    box(5, 44, 22, 9, "文献语义检索", "TF-IDF + 余弦相似度\n混合检索", fc="#E6F1FB", ec="#185FA5")
    box(29, 44, 22, 9, "关键词提取", "TF-IDF / TextRank\n词性过滤", fc="#E6F1FB", ec="#185FA5")
    box(53, 44, 22, 9, "摘要生成", "TextRank / LSA\n抽取式摘要", fc="#E6F1FB", ec="#185FA5")
    box(77, 44, 22, 9, "文献推荐", "向量余弦相似度\n相关文献推荐", fc="#E6F1FB", ec="#185FA5")

    # 辅助功能
    box(30, 28, 50, 8, "辅助功能：文献库浏览 · 结果可视化 · 参数设置 · 异常提示", "",
        fc="#F1EFE8", ec="#5F5E5A", tc="#2C2C2A", fs=9.5)

    # 底层：基础支撑
    box(8, 12, 30, 9, "NLP 基础", "jieba 分词 · 词性标注\n自定义词典 · 停用词", fc="#EAF3DE", ec="#3B6D11", tc="#27500A")
    box(42, 12, 30, 9, "索引与向量", "TF-IDF 向量化\n余弦相似度", fc="#EAF3DE", ec="#3B6D11", tc="#27500A")
    box(76, 12, 28, 9, "数据存储", "MySQL 文献表\n检索日志", fc="#EAF3DE", ec="#3B6D11", tc="#27500A")

    # 连接线：系统 -> 各功能
    for cx in [16, 40, 64, 88]:
        line((55, 60), (cx, 53))
    # 系统 -> 辅助
    line((55, 60), (55, 36))
    # 功能 -> 基础支撑（示意）
    for sx in [16, 40, 64, 88]:
        line((sx, 44), (sx, 21))
    # 基础层内部横向
    line((38, 16.5), (42, 16.5))
    line((72, 16.5), (76, 16.5))

    # 图例说明
    ax.text(5, 5, "蓝色 = 核心功能（4 个，对应 4 名成员分工）  灰色 = 辅助功能  绿色 = 底层技术支撑",
            fontsize=8, color="#909399")

    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "功能分解图.png"), bbox_inches="tight", facecolor="white")
    plt.close()
    print("已生成 功能分解图.png")


if __name__ == "__main__":
    draw_architecture()
    draw_modules()
