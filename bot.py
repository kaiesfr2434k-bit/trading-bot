import os
import asyncio
import aiohttp
from telegram import Update, Bot
from telegram.ext import Application, CommandHandler, ContextTypes
from datetime import datetime

# ─── Config (Railway Environment Variables) ───────────────────────────────────
TELEGRAM_TOKEN   = os.environ.get("TELEGRAM_TOKEN", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ALLOWED_CHAT_ID  = os.environ.get("ALLOWED_CHAT_ID", "")  # your telegram chat id

# ─── Binance Price Fetch ───────────────────────────────────────────────────────
async def get_price(symbol: str) -> dict:
    """Fetch live price + 24h change from Binance"""
    sym = symbol.upper().replace("/", "")
    if not sym.endswith("USDT"):
        sym += "USDT"
    try:
        async with aiohttp.ClientSession() as session:
            url = f"https://api.binance.com/api/v3/ticker/24hr?symbol={sym}"
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as r:
                if r.status == 200:
                    d = await r.json()
                    return {
                        "symbol": sym,
                        "price": float(d["lastPrice"]),
                        "change": float(d["priceChangePercent"]),
                        "high": float(d["highPrice"]),
                        "low": float(d["lowPrice"]),
                        "volume": float(d["volume"]),
                        "ok": True
                    }
    except:
        pass
    return {"ok": False}

# ─── Claude AI Signal Generator ───────────────────────────────────────────────
async def generate_signal(pair: str, timeframe: str, price_data: dict) -> str:
    """Call Claude API to generate trading signal"""
    price_context = ""
    if price_data.get("ok"):
        price_context = f"""
Current Market Data:
- Price: ${price_data['price']:,.2f}
- 24h Change: {price_data['change']:+.2f}%
- 24h High: ${price_data['high']:,.2f}
- 24h Low: ${price_data['low']:,.2f}
"""

    prompt = f"""You are an elite crypto trading signal provider.

Generate a precise scalping signal for {pair} on the {timeframe} timeframe.
{price_context}

Respond ONLY in this exact format (no extra text):

🎯 SIGNAL: [LONG/SHORT/WAIT]
📊 Pair: {pair} | TF: {timeframe}
💰 Entry Zone: [price or range]
🛑 Stop Loss: [price]
✅ Take Profit 1: [price]
✅ Take Profit 2: [price]
📈 R:R Ratio: [X:X]
⚡ Edge: [strategy name, 3-4 words]
📋 Setup: [2 sentence description]
🔍 Confirmation: [what to wait for before entry]
⚠️ Invalidation: [what cancels this setup]
🏆 Confidence: [Low/Medium/High]
⏰ Valid for: [timeframe, e.g. "next 2-4 candles"]

---
⚡ ALGO EDGE PRO | {datetime.now().strftime('%H:%M UTC')}"""

    headers = {
        "Content-Type": "application/json",
        "x-api-key": ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01"
    }
    body = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 600,
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.anthropic.com/v1/messages",
                json=body, headers=headers,
                timeout=aiohttp.ClientTimeout(total=20)
            ) as r:
                if r.status == 200:
                    data = await r.json()
                    return data["content"][0]["text"]
                else:
                    return "❌ AI signal generation failed. Try again."
    except Exception as e:
        return f"❌ Error: {str(e)[:80]}"

# ─── Strategy Explainer ───────────────────────────────────────────────────────
async def generate_strategy(pair: str, strategy_type: str) -> str:
    prompt = f"""Explain this trading strategy concisely for {pair}:
Strategy: {strategy_type}

Format EXACTLY like this (no extra text):

📚 STRATEGY: {strategy_type}
📊 Pair: {pair}

🔑 Core Logic:
[2-3 sentences]

✅ Entry Conditions:
• [condition 1]
• [condition 2]
• [condition 3]

🚫 Avoid When:
• [condition 1]
• [condition 2]

💡 Pro Tip:
[1 key insight]

⚡ ALGO EDGE PRO"""

    headers = {
        "Content-Type": "application/json",
        "x-api-key": ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01"
    }
    body = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 500,
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.anthropic.com/v1/messages",
                json=body, headers=headers,
                timeout=aiohttp.ClientTimeout(total=20)
            ) as r:
                if r.status == 200:
                    data = await r.json()
                    return data["content"][0]["text"]
    except:
        pass
    return "❌ Strategy generation failed."

# ─── Command Handlers ─────────────────────────────────────────────────────────

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = """⚡ *ALGO EDGE PRO BOT*
_AI-Powered Trading Signals_

*Commands:*
/signal \[pair\] \[timeframe\] — Get AI signal
/price \[pair\] — Live price
/strategy \[pair\] \[type\] — Strategy guide
/help — Show all commands

*Examples:*
`/signal BTC 5m`
`/signal ETH 15m`
`/price BTC`
`/strategy BTC liquidity_sweep`

⚠️ _Not financial advice. Trade at your own risk._"""
    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = """📖 *ALGO EDGE PRO — HELP*

*/signal* \[pair\] \[timeframe\]
Generate AI trading signal
• Timeframes: 1m 3m 5m 15m 30m 1h 4h
• Example: `/signal BTC 5m`

*/price* \[pair\]
Get live Binance price \+ 24h stats
• Example: `/price ETH`

*/strategy* \[pair\] \[type\]
Get strategy explanation
• Types: order\_block, bos, fvg, liquidity\_sweep, ema\_cross, rsi\_divergence
• Example: `/strategy BTC order\_block`

*/pairs* — Show supported pairs
*/start* — Welcome message"""
    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_signal(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    args = ctx.args
    if len(args) < 1:
        await update.message.reply_text("Usage: `/signal BTC 5m`\nExample: `/signal ETH 15m`", parse_mode="Markdown")
        return

    pair = args[0].upper()
    if not pair.endswith("USDT"):
        pair = pair + "/USDT"
    timeframe = args[1] if len(args) > 1 else "5m"

    valid_tfs = ["1m","3m","5m","15m","30m","1h","4h"]
    if timeframe not in valid_tfs:
        await update.message.reply_text(f"❌ Invalid timeframe. Use: {', '.join(valid_tfs)}")
        return

    # Send loading message
    loading_msg = await update.message.reply_text(
        f"⏳ Analyzing {pair} {timeframe}...\n_Fetching price \+ generating AI signal_",
        parse_mode="Markdown"
    )

    # Fetch price and generate signal concurrently
    price_sym = pair.replace("/", "")
    price_data, signal_text = await asyncio.gather(
        get_price(price_sym),
        generate_signal(pair, timeframe, {})
    )

    # Regenerate with price context if available
    if price_data.get("ok"):
        signal_text = await generate_signal(pair, timeframe, price_data)

    # Delete loading message and send signal
    try:
        await loading_msg.delete()
    except:
        pass

    await update.message.reply_text(signal_text, parse_mode="Markdown")


async def cmd_price(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    args = ctx.args
    if not args:
        await update.message.reply_text("Usage: `/price BTC`", parse_mode="Markdown")
        return

    sym = args[0].upper()
    data = await get_price(sym)

    if not data.get("ok"):
        await update.message.reply_text(f"❌ Could not fetch price for {sym}.\nMake sure it's a valid Binance pair.")
        return

    arrow = "🟢" if data["change"] >= 0 else "🔴"
    sign  = "+" if data["change"] >= 0 else ""
    text = f"""{arrow} *{data['symbol']}*

💰 Price: `${data['price']:,.4f}`
📈 24h Change: `{sign}{data['change']:.2f}%`
🔼 24h High: `${data['high']:,.4f}`
🔽 24h Low: `${data['low']:,.4f}`
📊 Volume: `{data['volume']:,.0f}`

⏰ {datetime.now().strftime('%H:%M:%S UTC')}"""
    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_strategy(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    args = ctx.args
    if len(args) < 1:
        await update.message.reply_text(
            "Usage: `/strategy BTC order_block`\n\nTypes: `order_block` `bos` `fvg` `liquidity_sweep` `ema_cross` `rsi_divergence`",
            parse_mode="Markdown"
        )
        return

    pair = args[0].upper()
    if not pair.endswith("USDT"):
        pair += "/USDT"
    strategy_type = " ".join(args[1:]).replace("_", " ").title() if len(args) > 1 else "Order Block"

    loading = await update.message.reply_text("⏳ Generating strategy guide...")
    result = await generate_strategy(pair, strategy_type)
    try:
        await loading.delete()
    except:
        pass
    await update.message.reply_text(result, parse_mode="Markdown")


async def cmd_pairs(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = """📊 *SUPPORTED PAIRS*

*Crypto (Binance):*
BTC ETH SOL BNB XRP
DOGE AVAX ARB MATIC

*Forex (Price Action only):*
EURUSD GBPUSD USDJPY
XAUUSD GBPJPY

_Usage: `/signal BTC 5m` or `/price ETH`_"""
    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_unknown(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "❓ Unknown command. Type /help to see all commands."
    )

# ─── Main ─────────────────────────────────────────────────────────────────────
def main():
    if not TELEGRAM_TOKEN:
        print("❌ TELEGRAM_TOKEN not set in environment variables!")
        return
    if not ANTHROPIC_API_KEY:
        print("❌ ANTHROPIC_API_KEY not set in environment variables!")
        return

    print("🚀 ALGO EDGE PRO Bot starting...")
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start",    cmd_start))
    app.add_handler(CommandHandler("help",     cmd_help))
    app.add_handler(CommandHandler("signal",   cmd_signal))
    app.add_handler(CommandHandler("price",    cmd_price))
    app.add_handler(CommandHandler("strategy", cmd_strategy))
    app.add_handler(CommandHandler("pairs",    cmd_pairs))

    print("✅ Bot is running! Waiting for commands...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
