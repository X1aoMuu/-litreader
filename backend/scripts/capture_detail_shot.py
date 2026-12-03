# -*- coding: utf-8 -*-
"""验证"检索结果 -> 文献详情抽屉"这条新链路，产出对照截图。

用法：python scripts/capture_detail_shot.py
"""
import os
import time

from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(os.path.dirname(BASE_DIR), "report_shots")
os.makedirs(OUT_DIR, exist_ok=True)

FRONT_URL = "http://localhost:5173"


def main():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1400, "height": 950})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

        # 登录
        page.goto(FRONT_URL, wait_until="networkidle")
        time.sleep(1.5)
        page.fill("input[placeholder='请输入用户名']", "demo")
        page.fill("input[placeholder*='密码']", "123456")
        page.click("button.el-button--primary")
        page.wait_for_selector("button:has-text('退出登录')", timeout=15000)
        time.sleep(1)

        # 检索
        page.fill("input[placeholder*='图像分类']", "深度学习 图像分类")
        page.click("button.el-button--primary:has-text('检索')")
        time.sleep(3)
        page.click("button.el-button--primary:has-text('检索')")
        time.sleep(1.5)

        # 打开第一条的详情
        page.click("text=查看详情")
        page.wait_for_selector(".detail-title", timeout=10000)
        time.sleep(1.2)
        page.screenshot(path=os.path.join(OUT_DIR, "08_检索结果点开详情.png"))
        print("详情标题:", page.inner_text(".detail-title"))

        # 点相似文献继续看
        first_related = page.locator(".related-item").first
        rel_title = first_related.locator(".related-title").inner_text()
        first_related.click()
        time.sleep(1.5)
        page.screenshot(path=os.path.join(OUT_DIR, "09_详情内跳转相似文献.png"))
        print("跳转后标题:", page.inner_text(".detail-title"), "| 原相似文献:", rel_title)

        # 关闭抽屉
        page.click("text=关闭")
        time.sleep(0.8)

        # 推荐页的详情入口
        page.click("text=文献推荐")
        time.sleep(1.5)
        page.click(".doc-detail-btn >> nth=0")
        page.wait_for_selector(".detail-title", timeout=10000)
        time.sleep(1)
        page.screenshot(path=os.path.join(OUT_DIR, "10_推荐页文献详情.png"))

        browser.close()

    print("JS/控制台错误:", errors if errors else "无")


if __name__ == "__main__":
    main()
