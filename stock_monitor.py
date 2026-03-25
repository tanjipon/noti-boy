#!/usr/bin/env python3
import asyncio
import urllib.request
import urllib.parse
import json
import os
import sys
from datetime import datetime

# ── 設定區（必填）──────────────────────────────────────────────────────────────
PRODUCT_URL = "https://ec.elifemall.com.tw/products/2154913"
CHECK_INTERVAL_SECONDS = 1          # 每 60 秒檢查一次

# LINE Messaging API 設定
# Channel Access Token：LINE Developers Console → 你的 Channel → Messaging API → Channel access token
LINE_CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")

# 接收通知的 User ID：LINE app → 設定 → 個人檔案 → 你的 ID (U 開頭)
# 也可以是 Group ID (C 開頭) 或 Room ID (R 開頭)
LINE_USER_ID              = os.environ.get("LINE_USER_ID", "")

if not LINE_CHANNEL_ACCESS_TOKEN or not LINE_USER_ID:
    print("❌ 請設定環境變數 LINE_CHANNEL_ACCESS_TOKEN 和 LINE_USER_ID")
    sys.exit(1)
# ───────────────────────────────────────────────────────────────────────────────

OUT_OF_STOCK_KEYWORDS = [
    "補貨中", "缺貨", "售完", "已售完", "無庫存",
    "out of stock", "sold out", "notify me",
]

IN_STOCK_KEYWORDS = [
    "加入購物車", "立即購買", "add to cart",
]


def send_line_message(messages: list[dict]) -> bool:
    """
    呼叫 LINE Messaging API 發送 Push Message。
    messages 格式參考：https://developers.line.biz/en/reference/messaging-api/#message-objects
    """
    url = "https://api.line.me/v2/bot/message/push"
    payload = json.dumps({
        "to": LINE_USER_ID,
        "messages": messages,
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {LINE_CHANNEL_ACCESS_TOKEN}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            if res.status == 200:
                print("  ✅ LINE 訊息已發送")
                return True
            else:
                body = res.read().decode()
                print(f"  ⚠️  LINE API 回應 {res.status}：{body}")
                return False
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"  ❌ LINE API 錯誤 {e.code}：{body}")
        return False
    except Exception as e:
        print(f"  ❌ 發送失敗：{e}")
        return False


def notify_restock(product_name: str):
    """發送補貨通知（Flex Message，按鈕可直接開啟商品頁）"""
    messages = [
        {
            "type": "flex",
            "altText": f"🛒 補貨通知：{product_name}",
            "contents": {
                "type": "bubble",
                "header": {
                    "type": "box",
                    "layout": "vertical",
                    "backgroundColor": "#E8364F",
                    "contents": [
                        {
                            "type": "text",
                            "text": "🛒 補貨通知",
                            "color": "#FFFFFF",
                            "weight": "bold",
                            "size": "xl",
                        }
                    ],
                },
                "body": {
                    "type": "box",
                    "layout": "vertical",
                    "spacing": "md",
                    "contents": [
                        {
                            "type": "text",
                            "text": product_name,
                            "wrap": True,
                            "weight": "bold",
                            "size": "md",
                        },
                        {
                            "type": "text",
                            "text": f"時間：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                            "color": "#888888",
                            "size": "sm",
                        },
                        {
                            "type": "text",
                            "text": "商品現在有貨，請盡快前往購買！",
                            "wrap": True,
                            "size": "sm",
                            "color": "#333333",
                        },
                    ],
                },
                "footer": {
                    "type": "box",
                    "layout": "vertical",
                    "contents": [
                        {
                            "type": "button",
                            "style": "primary",
                            "color": "#E8364F",
                            "action": {
                                "type": "uri",
                                "label": "前往購買",
                                "uri": PRODUCT_URL,
                            },
                        }
                    ],
                },
            },
        }
    ]
    return send_line_message(messages)


def notify_startup():
    """發送啟動確認訊息"""
    messages = [
        {
            "type": "text",
            "text": (
                f"✅ 補貨監控器已啟動\n"
                f"商品頁面：{PRODUCT_URL}\n"
                f"檢查頻率：每 {CHECK_INTERVAL_SECONDS} 秒\n"
                f"補貨時會立即通知你！"
            ),
        }
    ]
    return send_line_message(messages)


async def check_stock(playwright) -> dict:
    """用 Playwright 開啟頁面，回傳庫存狀態"""
    browser = await playwright.chromium.launch(headless=True)
    context = await browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        )
    )
    page = await context.new_page()

    result = {
        "in_stock": False,
        "product_name": "未知商品",
        "status_text": "",
        "error": None,
    }

    try:
        await page.goto(PRODUCT_URL, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(3)  # 等待 JS 完全渲染

        page_text = (await page.inner_text("body")).strip()

        # 取得商品名稱
        try:
            title_el = await page.query_selector("h1")
            if title_el:
                result["product_name"] = (await title_el.inner_text()).strip()
        except Exception:
            pass

        if result["product_name"] == "未知商品":
            result["product_name"] = await page.title()

        # 判斷庫存
        has_out_of_stock = any(kw in page_text for kw in OUT_OF_STOCK_KEYWORDS)
        has_in_stock     = any(kw in page_text for kw in IN_STOCK_KEYWORDS)

        if has_in_stock and not has_out_of_stock:
            result["in_stock"] = True
            result["status_text"] = "✅ 有貨（找到購買按鈕）"
        elif has_out_of_stock:
            result["in_stock"] = False
            matched = [kw for kw in OUT_OF_STOCK_KEYWORDS if kw in page_text]
            result["status_text"] = f"❌ 缺貨（{', '.join(matched)}）"
        else:
            result["in_stock"] = False
            result["status_text"] = "⚠️  無法判斷（請手動確認頁面）"

    except Exception as e:
        result["error"] = str(e)
    finally:
        await browser.close()

    return result


async def main():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("❌ 請先安裝 Playwright：")
        print("   pip install playwright")
        print("   playwright install chromium")
        return

    print("=" * 55)
    print("  全國電子補貨監控器啟動")
    print(f"  目標：{PRODUCT_URL}")
    print(f"  頻率：每 {CHECK_INTERVAL_SECONDS} 秒檢查一次")
    print("  按 Ctrl+C 停止")
    print("=" * 55)

    print("\n發送 LINE 測試訊息...")
    notify_startup()

    last_status = None

    async with async_playwright() as playwright:
        check_count = 0
        while True:
            check_count += 1
            now = datetime.now().strftime("%H:%M:%S")
            print(f"\n[{now}] 第 {check_count} 次檢查...", end=" ", flush=True)

            result = await check_stock(playwright)

            if result["error"]:
                print(f"⚠️  錯誤：{result['error']}")
            else:
                print(result["status_text"])
                print(f"  商品：{result['product_name']}")

                # 狀態從「缺貨」→「有貨」才通知，避免重複發送
                if result["in_stock"] and last_status is False:
                    print("\n🔔 補貨啦！發送 LINE 通知中...")
                    notify_restock(result["product_name"])

                last_status = result["in_stock"]

            print(f"  下次檢查：{CHECK_INTERVAL_SECONDS} 秒後", flush=True)
            await asyncio.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n監控已停止。")