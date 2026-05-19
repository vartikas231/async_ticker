# app/news.py
import asyncio
import os
import time
import aiohttp
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

# ─── Data Model ──────────────────────────────────────────────────────
@dataclass
class NewsArticle:
    ticker:      str
    headline:    str
    source:      str
    published:   str
    url:         str
    sentiment:   str    # "Bullish" | "Bearish" | "Neutral"
    score:       float  # 0.0 to 1.0

    def sentiment_emoji(self) -> str:
        if self.sentiment == "Bullish":  return "🟢"
        if self.sentiment == "Bearish":  return "🔴"
        return "🟡"

    def format(self) -> str:
        return (
            f"  {self.sentiment_emoji()} {self.headline}\n"
            f"     Source: {self.source} | {self.published}\n"
            f"     Sentiment: {self.sentiment} ({self.score:.2f})\n"
            f"     {self.url}"
        )


# ─── Sentiment Score → Label ──────────────────────────────────────────
def score_to_sentiment(score: float) -> str:
    if score >= 0.3:  return "Bullish"
    if score <= -0.3: return "Bearish"
    return "Neutral"


# ─── US News via Finnhub ──────────────────────────────────────────────
async def fetch_us_news(
    session:    aiohttp.ClientSession,
    ticker:     str,
    api_key:    str
) -> list[NewsArticle]:
    """Fetches US stock news from Finnhub with sentiment."""

    # Finnhub needs date range — last 7 days
    today     = time.strftime("%Y-%m-%d")
    week_ago  = time.strftime("%Y-%m-%d", time.localtime(time.time() - 7 * 86400))

    url = "https://finnhub.io/api/v1/company-news"
    params = {
        "symbol": ticker,
        "from":   week_ago,
        "to":     today,
        "token":  api_key
    }

    articles: list[NewsArticle] = []

    try:
        async with session.get(url, params=params) as response:
            data = await response.json()

            # Take only first 3 articles
            for item in data[:3]:
                score     = float(item.get("sentiment", 0))
                sentiment = score_to_sentiment(score)

                articles.append(NewsArticle(
                    ticker    = ticker,
                    headline  = item.get("headline", "No headline"),
                    source    = item.get("source",   "Unknown"),
                    published = time.strftime(
                        "%b %d %Y",
                        time.localtime(item.get("datetime", 0))
                    ),
                    url       = item.get("url",      "No URL"),
                    sentiment = sentiment,
                    score     = score
                ))

    except Exception as e:
        print(f"⚠️  Finnhub fetch failed for {ticker}: {e}")

    return articles


# ─── Indian News via yfinance ─────────────────────────────────────────
async def fetch_indian_news(ticker: str) -> list[NewsArticle]:
    """
    Fetches Indian stock news via yfinance.
    Runs in executor so it doesn't block the async loop.
    """
    import yfinance as yf  # type: ignore[import-untyped]

    articles: list[NewsArticle] = []

    try:
        # yfinance is not async — run in thread pool
        loop   = asyncio.get_event_loop()
        data   = await loop.run_in_executor(
            None,
            lambda: yf.Ticker(ticker).news
        )

        for item in (data or [])[:3]:
            content   = item.get("content", {})
            title     = content.get("title",  "No headline")
            pub_date  = content.get("pubDate", "")[:10]
            link      = content.get("canonicalUrl", {}).get("url", "No URL")
            provider  = content.get("provider", {}).get("displayName", "Unknown")

            articles.append(NewsArticle(
                ticker    = ticker,
                headline  = title,
                source    = provider,
                published = pub_date,
                url       = link,
                sentiment = "Neutral",   # yfinance has no sentiment score
                score     = 0.0
            ))

    except Exception as e:
        print(f"⚠️  yfinance news failed for {ticker}: {e}")

    return articles


# ─── Main Orchestrator ────────────────────────────────────────────────
async def fetch_all_news(
    *tickers: str
) -> dict[str, list[NewsArticle]]:
    """
    Routes each ticker to the right API:
    - US stocks  → Finnhub
    - Indian     → yfinance

    All requests fire simultaneously via asyncio.gather.
    Java brain: CompletableFuture.allOf(...)
    """
    finnhub_key = os.getenv("FINNHUB_API_KEY", "")

    if not finnhub_key:
        raise ValueError("FINNHUB_API_KEY not found in .env file")

    async with aiohttp.ClientSession() as session:

        tasks = []
        for ticker in tickers:
            is_indian = ".NS" in ticker or ".BO" in ticker

            if is_indian:
                tasks.append(fetch_indian_news(ticker))
            else:
                tasks.append(fetch_us_news(session, ticker, finnhub_key))

        results = await asyncio.gather(*tasks)

    return dict(zip(tickers, results))