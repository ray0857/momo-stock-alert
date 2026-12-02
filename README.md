# momo PS5 Stock Alert

Checks the momo product page for product ID **14882040** and sends a Telegram message when the page changes from out of stock to in stock.

Product: [SONY PS5 Slim 數位版](https://www.momoshop.com.tw/product/14882040)

## Setup

1. Open **Settings → Secrets and variables → Actions** in this repository.
2. Add these **Repository secrets**:
   - `TELEGRAM_BOT_TOKEN`: the token from BotFather (never commit or share it).
   - `TELEGRAM_CHAT_ID`: your Telegram chat ID.
3. Open **Actions**, select **momo PS5 Stock Alert**, and enable workflows if GitHub asks.
4. Choose **Run workflow**. Select `test_telegram` to send a test message, or leave it false to check stock.

The scheduled workflow checks every five minutes. GitHub may delay scheduled runs, so this is not a guaranteed real-time alert.

## Important limitations

momo may change its page markup, block automated requests, or render inventory information dynamically. The monitor deliberately reports an error rather than claiming stock is available when it cannot reliably identify a stock signal. Check the product page manually before purchasing.

The workflow stores the last known stock state in `stock_state.json` to avoid sending a message on every run.
