# app/news.py
# =============================================================================
# NEWS FETCHER — Async news with citations and sentiment
# =============================================================================
# WHY THIS FILE EXISTS:
#   Price + technicals tell you WHAT is happening.
#   News tells you WHY it's happening.
#   This file fetches cited news articles for any ticker.
#
# KEY PYTHON CONCEPTS IN THIS FILE:
#   1. async/await      — non-blocking I/O (fetch multiple APIs simultaneously)
#   2. asyncio.gather   — run multiple coroutines in parallel
#   3. aiohttp          — async HTTP client (like httpx but async-native)
#   4. Routing logic    — US stocks → Finnhub, Indian stocks → yfinance
#
# LANGCHAIN CONNECTION:
#   async/await is the BACKBONE of LangChain agents.
#   Every LangChain agent runs asynchronously:
#     result = await agent.ainvoke({"input": "analyze AAPL"})
#   The 'a' prefix on LangChain methods = async version
#   ainvoke, astream, arun — all use the same async/await you're learning here.
#
# JAVA BRAIN:
#   async def  = returns CompletableFuture automatically
#   await      = .get() on a CompletableFuture (but non-blocking)
#   asyncio.gather = CompletableFuture.allOf(future1, future2, future3)
# =============================================================================

# asyncio — Python's built-in async runtime
# Think of it as the "event loop manager"
# It decides which coroutine runs when, handles pausing and resuming
import asyncio

# os — operating system interface
# We use os.getenv() to read environment variables from .env file
# NEVER hardcode API keys — always read from environment
import os

# time — for date calculations and timestamp formatting
import time

# aiohttp — async HTTP client library
# Regular requests library = BLOCKING (waits for response before continuing)
# aiohttp = NON-BLOCKING (can send 4 requests and wait for all simultaneously)
import aiohttp

# dataclass — same as in models.py, auto-generates __init__ etc.
from dataclasses import dataclass

# load_dotenv reads our .env file and loads variables into environment
# So os.getenv("FINNHUB_API_KEY") works after this is called
from dotenv import load_dotenv

# Call load_dotenv() at module level — runs once when file is imported
load_dotenv()


# =============================================================================
# DATA MODEL — One news article with citation info
# =============================================================================
@dataclass
class NewsArticle:
    ticker:    str    # which stock this article is about
    headline:  str    # article title
    source:    str    # publisher e.g. "Bloomberg", "Economic Times"
    published: str    # date string e.g. "May 19 2026"
    url:       str    # full URL — this IS the citation
    sentiment: str    # "Bullish" | "Bearish" | "Neutral"
    score:     float  # sentiment score: positive = bullish, negative = bearish

    def sentiment_emoji(self) -> str:
        # Simple mapping from sentiment string to visual indicator
        if self.sentiment == "Bullish":  return "🟢"
        if self.sentiment == "Bearish":  return "🔴"
        return "🟡"  # Neutral

    def format(self) -> str:
        # Multi-line f-string — backslash continues the string on next line
        # \n is newline character (same as Java)
        return (
            f"  {self.sentiment_emoji()} {self.headline}\n"
            f"     Source: {self.source} | {self.published}\n"
            f"     Sentiment: {self.sentiment} ({self.score:.2f})\n"
            f"     {self.url}"
        )


# =============================================================================
# HELPER — Convert numeric sentiment score to human readable label
# =============================================================================
def score_to_sentiment(score: float) -> str:
    # Finnhub returns sentiment as a float between -1.0 and 1.0
    # We convert to our simple 3-way label
    if score >= 0.3:  return "Bullish"   # Positive news
    if score <= -0.3: return "Bearish"   # Negative news
    return "Neutral"                      # Mixed or neutral news


# =============================================================================
# COROUTINE 1 — Fetch US stock news from Finnhub
# =============================================================================
# 'async def' defines a COROUTINE — a function that can be paused and resumed
# It does NOT run immediately when called
# It returns a COROUTINE OBJECT that needs to be 'await'ed to actually run
#
# LANGCHAIN CONNECTION:
#   Every LangChain tool that calls an API is an async def like this one.
#   When an agent calls a tool, it awaits the result — same pattern exactly.
async def fetch_us_news(
    session: aiohttp.ClientSession,  # Shared HTTP session — reuse connections
    ticker:  str,                    # US stock ticker e.g. "AAPL"
    api_key: str                     # Finnhub API key from .env
) -> list[NewsArticle]:
    """
    Fetches US stock news from Finnhub API asynchronously.
    Returns up to 3 articles with sentiment scores and source URLs.
    """

    # Calculate date range — Finnhub needs explicit from/to dates
    # time.strftime formats a timestamp as a date string
    today    = time.strftime("%Y-%m-%d")
    # time.time() = current timestamp in seconds
    # 7 * 86400 = 7 days in seconds (86400 seconds per day)
    week_ago = time.strftime("%Y-%m-%d", time.localtime(time.time() - 7 * 86400))

    # API endpoint URL
    url = "https://finnhub.io/api/v1/company-news"

    # Query parameters — appended to URL as ?symbol=AAPL&from=...&to=...&token=...
    # JAVA BRAIN: like a Map<String, String> passed as query params
    params = {
        "symbol": ticker,
        "from":   week_ago,
        "to":     today,
        "token":  api_key
    }

    articles: list[NewsArticle] = []

    try:
        # 'async with' = async context manager
        # Opens the HTTP request, gives us 'response' object
        # Automatically closes/cleans up when block exits
        # JAVA BRAIN: try-with-resources but async
        async with session.get(url, params=params) as response:

            # 'await' here means: "pause THIS coroutine until response arrives"
            # While paused, other coroutines (other tickers) can run
            # This is why async is faster — we don't waste time waiting
            data = await response.json()

            # data is now a Python list of article dicts
            # data[:3] = slice first 3 items (like subList(0, 3) in Java)
            for item in data[:3]:

                # .get() safely gets dict value — returns default if key missing
                # JAVA BRAIN: map.getOrDefault(key, defaultValue)
                score     = float(item.get("sentiment", 0))
                sentiment = score_to_sentiment(score)

                # Convert Unix timestamp to readable date
                # item.get("datetime", 0) = Unix timestamp (seconds since 1970)
                # time.localtime() converts to local time struct
                # time.strftime() formats it as "May 19 2026"
                published = time.strftime(
                    "%b %d %Y",
                    time.localtime(item.get("datetime", 0))
                )

                articles.append(NewsArticle(
                    ticker    = ticker,
                    headline  = item.get("headline", "No headline"),
                    source    = item.get("source",   "Unknown"),
                    published = published,
                    url       = item.get("url",      "No URL"),
                    sentiment = sentiment,
                    score     = score
                ))

    except Exception as e:
        print(f"⚠️  Finnhub fetch failed for {ticker}: {e}")

    return articles


# =============================================================================
# COROUTINE 2 — Fetch Indian stock news from yfinance
# =============================================================================
# yfinance is NOT async — it's a regular synchronous library
# But we need it to work inside our async system
# Solution: run_in_executor() — runs sync code in a thread pool
# so it doesn't BLOCK the async event loop
#
# JAVA BRAIN: CompletableFuture.supplyAsync(() -> syncMethod(), threadPool)
async def fetch_indian_news(ticker: str) -> list[NewsArticle]:
    """
    Fetches Indian stock news via yfinance.
    Uses run_in_executor to avoid blocking the async event loop.
    """

    # Import here to avoid circular imports at module level
    import yfinance as yf  # type: ignore[import-untyped]

    articles: list[NewsArticle] = []

    try:
        # asyncio.get_event_loop() gets the currently running event loop
        # The event loop is what manages all async operations
        loop = asyncio.get_event_loop()

        # run_in_executor(None, function) runs 'function' in a thread pool
        # None = use default thread pool executor
        # lambda: yf.Ticker(ticker).news = the sync function to run
        # await = wait for thread to complete without blocking event loop
        #
        # Without run_in_executor:
        #   yf.Ticker(ticker).news  ← BLOCKS everything for 1-2 seconds
        # With run_in_executor:
        #   Runs in background thread, event loop handles other coroutines
        data = await loop.run_in_executor(
            None,
            lambda: yf.Ticker(ticker).news
        )

        # yfinance news structure is nested:
        # data = [
        #   {
        #     "content": {
        #       "title": "...",
        #       "pubDate": "2026-05-19T...",
        #       "provider": {"displayName": "Economic Times"},
        #       "canonicalUrl": {"url": "https://..."}
        #     }
        #   }
        # ]
        for item in (data or [])[:3]:  # (data or []) handles None safely
            content  = item.get("content", {})
            title    = content.get("title",    "No headline")
            pub_date = content.get("pubDate",  "")[:10]  # "2026-05-19T..." → "2026-05-19"
            link     = content.get("canonicalUrl", {}).get("url", "No URL")
            provider = content.get("provider",     {}).get("displayName", "Unknown")

            articles.append(NewsArticle(
                ticker    = ticker,
                headline  = title,
                source    = provider,
                published = pub_date,
                url       = link,
                sentiment = "Neutral",  # yfinance doesn't provide sentiment scores
                score     = 0.0
            ))

    except Exception as e:
        print(f"⚠️  yfinance news failed for {ticker}: {e}")

    return articles


# =============================================================================
# ORCHESTRATOR — Fetch news for ALL tickers simultaneously
# =============================================================================
# This is the most important function in this file.
# It coordinates all the async fetching using asyncio.gather.
#
# asyncio.gather = "run ALL these coroutines at the same time"
# Think of it as firing multiple AJAX requests simultaneously in JavaScript
# or calling CompletableFuture.allOf() in Java
#
# TIMING EXAMPLE:
#   Sequential (without async): 4 tickers × 800ms = 3,200ms total
#   Parallel   (with gather):   4 tickers, all run at once = ~800ms total
#
# LANGCHAIN CONNECTION:
#   LangGraph parallel nodes use asyncio.gather internally.
#   When two agent nodes run in parallel in a graph, this is exactly
#   what LangGraph does under the hood. You're learning the foundation.
async def fetch_all_news(
    *tickers: str  # Any number of tickers — same *args pattern as fetcher.py
) -> dict[str, list[NewsArticle]]:
    """
    Routes each ticker to the correct news source and fetches all simultaneously.
    US stocks → Finnhub (with sentiment scores)
    Indian stocks → yfinance

    Returns:
        dict mapping ticker → list of articles
        e.g. {"AAPL": [article1, article2], "TCS.NS": [article3]}
    """

    # Read API key from environment — loaded from .env by load_dotenv() above
    finnhub_key = os.getenv("FINNHUB_API_KEY", "")

    # Validate API key exists before making any requests
    if not finnhub_key:
        raise ValueError("FINNHUB_API_KEY not found in .env file")

    # 'async with' for aiohttp.ClientSession
    # ClientSession manages a pool of HTTP connections
    # Reusing one session for all requests is more efficient
    # than creating a new connection for each request
    async with aiohttp.ClientSession() as session:

        # Build a list of COROUTINES — not running yet, just defined
        # JAVA BRAIN: List<CompletableFuture<List<NewsArticle>>>
        tasks = []
        for ticker in tickers:

            # Route to correct fetcher based on exchange
            is_indian = ".NS" in ticker or ".BO" in ticker

            if is_indian:
                # fetch_indian_news(ticker) creates a coroutine — not running yet
                tasks.append(fetch_indian_news(ticker))
            else:
                # fetch_us_news(session, ticker, key) — also not running yet
                tasks.append(fetch_us_news(session, ticker, finnhub_key))

        # NOW we run all coroutines simultaneously with asyncio.gather
        # *tasks unpacks the list: gather(task1, task2, task3, task4)
        # await pauses HERE until ALL tasks complete
        # results = list of return values in same order as tasks
        # JAVA BRAIN: CompletableFuture.allOf(tasks).join()
        results = await asyncio.gather(*tasks)

    # zip(tickers, results) pairs each ticker with its news results:
    # zip(("AAPL", "TCS.NS"), ([article1], [article2]))
    # → (("AAPL", [article1]), ("TCS.NS", [article2]))
    #
    # dict() converts those pairs into a dictionary:
    # {"AAPL": [article1], "TCS.NS": [article2]}
    return dict(zip(tickers, results))
