# app/main.py
import asyncio
from fetcher   import fetch_snapshots
from technical import analyze_technicals
from news      import fetch_all_news

TICKERS = ["AAPL", "NVDA", "TCS.NS", "RELIANCE.NS"]

# ── Live Prices ────────────────────────────────────────────────────
print("\n📊 LIVE PRICES")
print("─" * 55)
snapshots = fetch_snapshots(*TICKERS)
for snap in snapshots:
    print(f"{snap.symbol:<15} {snap.format_price():<20} {snap.exchange}")

# ── Technical Signals ──────────────────────────────────────────────
print("\n📈 TECHNICAL SIGNALS")
print("─" * 55)
for signal in analyze_technicals(*TICKERS):
    print(
        f"{signal.emoji()} {signal.symbol:<15} "
        f"RSI: {signal.rsi:<8} "
        f"MACD: {signal.macd:<10} "
        f"Signal: {signal.signal}"
    )
    print(f"   └─ {signal.reason}")

# ── News with Citations ────────────────────────────────────────────
print("\n📰 LATEST NEWS")
print("─" * 55)
news = asyncio.run(fetch_all_news(*TICKERS))

for ticker, articles in news.items():
    print(f"\n{ticker} — {len(articles)} articles")
    for article in articles:
        print(article.format())