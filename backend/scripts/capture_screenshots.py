"""用 Playwright（系统 Edge）对前端各页面截图，产出报告所需运行截图。

用法：python scripts/capture_screenshots.py
产出：litreader/report_shots/ 目录下的 PNG 截图。
"""
import os
import time

from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(os.path.dirname(BASE_DIR), "report_shots")
os.makedirs(OUT_DIR, exist_ok=True)

FRONT_URL = "http://localhost:5173"
VIEWPORT = {"width": 1400, "height": 900}


def shot(page, name, full_page=False):
    path = os.path.join(OUT_DIR, name)
    page.screenshot(path=path, full_page=full_page)
    print(f"已保存: {path}")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport=VIEWPORT)

        # 1. 登录页
        page.goto(FRONT_URL, wait_until="networkidle")
        time.sleep(1.5)
        shot(page, "01_登录页.png")

        # 2. 注册页
        page.click("text=立即注册")
        time.sleep(1)
        page.fill("input[placeholder='请输入用户名']", "demo")
        page.fill("input[placeholder*='密码']", "123456")
        page.fill("input[placeholder*='昵称']", "演示账号")
        shot(page, "02_注册页.png")

        # 2.5 切回登录模式，用已存在的 testuser 登录
        page.click("text=去登录")
        time.sleep(0.8)
        page.fill("input[placeholder='请输入用户名']", "testuser")
        page.fill("input[placeholder*='密码']", "123456")
        page.click("button.el-button--primary")
        time.sleep(2.5)
        page.wait_for_selector("button:has-text('退出登录')", timeout=10000)
        time.sleep(1)
        shot(page, "03_主界面_检索页.png", full_page=True)

        # 4. 检索功能
        page.fill("input[placeholder*='图像分类']", "深度学习 图像分类")
        # 先跑一次预热检索（首次请求含查询编码，耗时偏高，不截图）
        page.click("button.el-button--primary:has-text('检索')")
        time.sleep(3)
        # 再检索一次，截图里的耗时才是稳定值
        page.click("button.el-button--primary:has-text('检索')")
        time.sleep(2.5)
        shot(page, "04_检索结果.png", full_page=True)

        # 5. 关键词提取
        page.click(".tab-label:has-text('关键词提取')")
        time.sleep(1)
        page.locator("textarea:visible").first.fill(
            "随着深度学习技术的快速发展，卷积神经网络在图像分类任务中取得了显著进展。"
            "本文提出一种改进的残差网络结构，通过引入注意力机制增强特征表达能力。"
        )
        page.click("button.el-button--primary:has-text('提取')")
        time.sleep(3)
        shot(page, "05_关键词提取结果.png", full_page=True)

        # 6. 摘要生成（用页面自带的「填入示例文本」，与现场演示操作一致）
        page.click(".tab-label:has-text('摘要生成')")
        time.sleep(1)
        page.click("button:visible:has-text('填入示例文本')")
        time.sleep(0.5)
        page.click("button.el-button--primary:has-text('生成摘要')")
        time.sleep(3)
        shot(page, "06_摘要生成结果.png", full_page=True)

        # 7. 文献推荐（选《情感分析在电商评论中的应用研究》，推荐结果同主题最集中）
        page.click(".tab-label:has-text('文献推荐')")
        time.sleep(1.5)
        page.wait_for_selector(".doc-item", timeout=10000)
        page.locator(".doc-item:has-text('情感分析')").first.click()
        time.sleep(0.5)
        page.click("button:has-text('开始推荐')")
        time.sleep(3)
        shot(page, "07_文献推荐结果.png", full_page=True)

        browser.close()
    print("\n全部截图完成！")


if __name__ == "__main__":
    main()
