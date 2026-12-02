#!/usr/bin/env python3
"""Monitor a momo product page and notify Telegram when stock becomes available."""
import json
import os
import re
import sys
from html import unescape
from pathlib import Path

import requests

PRODUCT_ID = "14882040"
PRODUCT_URL = f"https://www.momoshop.com.tw/product/{PRODUCT_ID}"
PRODUCT_NAME = "SONY PS5 Slim 數位版 CFI-2118B01"
STATE_FILE = Path("stock_state.json")
TIMEOUT = 25

def telegram_send(message: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID GitHub Secrets")
    response = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data={"chat_id": chat_id, "text": message, "disable_web_page_preview": False},
        timeout=TIMEOUT,
    )
    try:
        payload = response.json()
    except ValueError:
        payload = {"description": response.text[:500]}
    if response.status_code >= 400 or not payload.get("ok"):
        # Never print the token or the full request URL in Actions logs.
        description = str(payload.get("description", "Unknown Telegram API error"))
        error_code = payload.get("error_code", response.status_code)
        raise RuntimeError(
            f"Telegram API rejected the message (HTTP {response.status_code}, "
            f"code {error_code}): {description}. "
            "Check TELEGRAM_BOT_TOKEN in GitHub Secrets and make sure you pressed "
            "Start in your bot chat; verify TELEGRAM_CHAT_ID."
        )

def fetch_stock_status() -> tuple[str, str]:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
    }
    response = requests.get(PRODUCT_URL, headers=headers, timeout=TIMEOUT)
    response.raise_for_status()
    html = unescape(response.text)
    if PRODUCT_ID not in html or ("PlayStation" not in html and "PS5" not in html):
        raise RuntimeError("Downloaded page does not look like the expected momo product page")

    visible = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", html, flags=re.I | re.S)
    visible = re.sub(r"<[^>]+>", " ", visible)
    visible = re.sub(r"\s+", " ", unescape(visible)).strip()

    out_patterns = [
        r"商品已售完", r"已售完", r"暫無庫存", r"目前無庫存",
        r"補貨中", r"缺貨", r"無法購買", r"暫停販售",
    ]
    for pattern in out_patterns:
        if re.search(pattern, visible, re.I):
            return "OUT_OF_STOCK", f"頁面出現缺貨文字：{pattern}"

    in_patterns = [r"加入購物車", r"立即購買", r"立即結帳"]
    for pattern in in_patterns:
        if re.search(pattern, visible, re.I):
            return "IN_STOCK", f"頁面出現購買按鈕文字：{pattern}"

    structured_patterns = [
        r'"(?:isInStock|inStock|canBuy|isSale)"\s*:\s*true',
        r'"(?:stockStatus|saleStatus)"\s*:\s*"(?:Y|1|ON|AVAILABLE|IN_STOCK)"',
    ]
    for pattern in structured_patterns:
        if re.search(pattern, html, re.I):
            return "IN_STOCK", "頁面內嵌資料顯示可購買"

    return "UNKNOWN", "頁面未提供可可靠判斷的庫存訊號；為避免誤報，暫不通知"

def load_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}

def save_state(status: str, detail: str) -> None:
    STATE_FILE.write_text(
        json.dumps({"status": status, "detail": detail}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

def main() -> int:
    if "--test-telegram" in sys.argv:
        telegram_send("✅ momo PS5 補貨監控測試成功！\nTelegram 通知設定正常。")
        print("Telegram test message sent.")
        return 0

    current, detail = fetch_stock_status()
    previous_state = load_state()
    previous = previous_state.get("status", "FIRST_RUN")
    print(f"Product: {PRODUCT_URL}")
    print(f"Previous: {previous}; Current: {current}; Detail: {detail}")

    if current == "UNKNOWN":
        raise RuntimeError(detail)

    if current == "IN_STOCK" and previous != "IN_STOCK":
        telegram_send(
            f"🎮 momo PS5 補貨通知！\n{PRODUCT_NAME}\n"
            f"商品目前顯示可購買，請盡快前往確認：\n{PRODUCT_URL}\n"
            f"（監控判斷：{detail}）"
        )
        print("Restock notification sent.")
    elif current == "OUT_OF_STOCK" and previous == "IN_STOCK":
        print("Product is out of stock again; future restock will trigger a new alert.")
    else:
        print("No stock-state change; no Telegram message.")

    save_state(current, detail)
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
