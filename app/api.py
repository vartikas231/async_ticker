# app/api.py
# =============================================================================
# FASTAPI ENDPOINT — Exposes our engine as a REST API
# =============================================================================
# WHY THIS FILE EXISTS:
#   Our engine works perfectly from the command line.
#   This file wraps it in a REST API so anything can call it:
#   - Your browser dashboard (Phase 2)
#   - Your WhatsApp alert system (Phase 2)
#   - A LangChain agent tool (Phase 2)
#   - Your phone app (Phase 3)
#
# KEY PYTHON CONCEPTS IN THIS FILE:
#   1. Pydantic models  — request/response validation (like @Valid in Spring)
#   2. async def routes — FastAPI routes are coroutines
#   3. Dependency wiring— importing and connecting all our modules
#   4. Error handling   — HTTPException for proper API error responses
#
# LANGCHAIN CONNECTION:
#   In Phase 2, we wrap this endpoint as a LangChain tool:
#     @tool
#     async def analyze_stocks(tickers: list[str]) -> dict:
#         return await analyze(AnalyzeRequest(tickers=tickers))
#   The entire engine becomes one tool an AI agent can call.
#   Your FastAPI knowledge + this file = instant LangChain tool.
#
# JAVA BRAIN:
#   FastAPI       = Spring Boot
#   @app.post()   = @PostMapping()
#   BaseModel     = @RequestBody with @Valid
#   HTTPException = ResponseStatusException
# =============================================================================

# asyncio — needed to run async functions from sync context
import asyncio

# FastAPI — the web framework
# HTTPException — for returning proper HTTP error codes (400, 404, 500 etc.)
from fastapi import FastAPI, HTTPException

# CORSMiddleware — allows browser to call this API from any domain
# Without this, your dashboard (localhost:3000) can't call API (localhost:8000)
from fastapi.middleware.cors import CORSMiddleware

# BaseModel — Pydantic's base class for data validation
# Pydantic automatically validates types when data comes in
# If someone sends {"tickers": 123} instead of ["AAPL"], Pydantic rejects it
# JAVA BRAIN: like @Valid + @NotNull + @Size annotations on a DTO
from pydantic import BaseModel

# Import our engine modules
from fetcher   import fetch_snapshots
from technical import analyze_technicals
from news      import fetch_all_news


# =============================================================================
# APP INSTANCE — The FastAPI application
# =============================================================================
# FastAPI() creates the application instance
# title, description, version appear in the /docs Swagger UI
# JAVA BRAIN: like creating the Spring ApplicationContext
app = FastAPI(
    title       = "AsyncTicker",
    description = "Real-time financial intelligence for US and Indian stocks",
    version     = "1.0.0"
)

# Add CORS middleware — allows cross-origin requests
# allow_origins=["*"] means ANY domain can call this API
# In production, replace "*" with your specific domain
app.add_middleware(
    CORSMiddleware,
    allow_origins  = ["*"],
    allow_methods  = ["*"],
    allow_headers  = ["*"],
)


# =============================================================================
# REQUEST MODEL — What the API expects to RECEIVE
# =============================================================================
# Pydantic BaseModel validates incoming JSON automatically
# FastAPI uses this to:
#   1. Parse the JSON body
#   2. Validate types
#   3. Return 422 Unprocessable Entity if validation fails
#
# Example valid request body:
#   {"tickers": ["AAPL", "TCS.NS"]}
class AnalyzeRequest(BaseModel):
    tickers: list[str]  # Must be a list of strings — Pydantic enforces this


# =============================================================================
# RESPONSE MODELS — What the API will RETURN
# =============================================================================
# These models define the exact shape of our JSON response
# Pydantic serializes our dataclasses to JSON using these models
# JAVA BRAIN: like @JsonProperty annotated response DTOs

class TechnicalResult(BaseModel):
    rsi:    float  # RSI value e.g. 72.48
    macd:   str    # "Bullish" | "Bearish" | "Neutral"
    signal: str    # "Watch" | "Overbought" | "Oversold" | "Avoid"
    reason: str    # Human readable explanation
    ma50:   float  # 50-day moving average
    ma200:  float  # 200-day moving average

class NewsResult(BaseModel):
    headline:  str    # Article title
    source:    str    # Publisher name
    published: str    # Date string
    sentiment: str    # "Bullish" | "Bearish" | "Neutral"
    url:       str    # Citation URL

class StockResult(BaseModel):
    price:     str                   # Formatted price e.g. "₹3,921.50 (+1.24%)"
    exchange:  str                   # "NSE" | "BSE" | "NASDAQ"
    technical: TechnicalResult | None  # None if technical analysis failed
                                       # 'X | None' = Optional<X> in Java
    news:      list[NewsResult]      # List of news articles (could be empty)


# =============================================================================
# ROUTE 1 — Health Check
# =============================================================================
# @app.get("/") = GET /
# JAVA BRAIN: @GetMapping("/")
# async def = this route is a coroutine — FastAPI handles it asynchronously
@app.get("/")
async def root() -> dict[str, str]:
    # Returns a simple JSON object to confirm API is running
    # FastAPI automatically converts Python dict to JSON response
    return {
        "status":  "running",
        "version": "1.0.0",
        "message": "AsyncTicker is live 🚀"
    }


# =============================================================================
# ROUTE 2 — Main Analysis Endpoint
# =============================================================================
# @app.post("/analyze") = POST /analyze
# JAVA BRAIN: @PostMapping("/analyze")
#
# FastAPI magic:
#   - 'request: AnalyzeRequest' → automatically parses + validates JSON body
#   - '-> dict[str, StockResult]' → automatically serializes return value to JSON
#   - HTTPException → automatically returns proper HTTP error response
@app.post("/analyze")
async def analyze(
    request: AnalyzeRequest  # FastAPI injects validated request body here
) -> dict[str, StockResult]:
    """
    Analyzes stocks and returns price, technicals, and news.

    Request body:
        {"tickers": ["AAPL", "TCS.NS", "RELIANCE.NS"]}

    Returns:
        Dict of ticker → full analysis result
    """

    # ── Input Validation ───────────────────────────────────────────────────
    if not request.tickers:
        # HTTPException = return HTTP 400 Bad Request with error message
        # JAVA BRAIN: throw new ResponseStatusException(HttpStatus.BAD_REQUEST)
        raise HTTPException(
            status_code = 400,
            detail      = "No tickers provided"
        )

    if len(request.tickers) > 10:
        raise HTTPException(
            status_code = 400,
            detail      = "Max 10 tickers per request — API rate limits"
        )

    # Unpack to variable for cleaner code below
    tickers = request.tickers

    # ── Step 1: Fetch Live Prices ──────────────────────────────────────────
    # *tickers unpacks the list: fetch_snapshots("AAPL", "TCS.NS", ...)
    # This is the *args unpacking operator — opposite of collecting args
    # Collecting: def f(*args) — gathers multiple args INTO a tuple
    # Unpacking:  f(*list)    — spreads a list INTO multiple args
    snapshots = fetch_snapshots(*tickers)

    # Build a dict for O(1) lookup by ticker symbol
    # {snap.symbol: snap for snap in snapshots} = dict comprehension
    # JAVA BRAIN: snapshots.stream().collect(Collectors.toMap(s -> s.symbol, s -> s))
    snap_map = {s.symbol: s for s in snapshots}

    # ── Step 2: Technical Analysis ─────────────────────────────────────────
    # analyze_technicals returns a GENERATOR — we iterate it to collect results
    # We collect into a dict for fast lookup by ticker symbol
    tech_map: dict[str, TechnicalResult] = {}
    for signal in analyze_technicals(*tickers):
        tech_map[signal.symbol] = TechnicalResult(
            rsi    = signal.rsi,
            macd   = signal.macd,
            signal = signal.signal,
            reason = signal.reason,
            ma50   = signal.ma50,
            ma200  = signal.ma200
        )

    # ── Step 3: News Fetching ──────────────────────────────────────────────
    # 'await' here because fetch_all_news is async
    # FastAPI routes are async, so we can 'await' inside them directly
    # No need for asyncio.run() — FastAPI's event loop handles it
    news_map = await fetch_all_news(*tickers)

    # ── Step 4: Build Response ─────────────────────────────────────────────
    result: dict[str, StockResult] = {}

    for ticker in tickers:
        # .get() returns None if ticker not in dict (fetch might have failed)
        snap     = snap_map.get(ticker)
        tech     = tech_map.get(ticker)
        articles = news_map.get(ticker, [])  # default to empty list

        # Skip tickers where price fetch failed completely
        if not snap:
            continue

        # List comprehension to convert NewsArticle → NewsResult
        # [expression for item in iterable]
        # JAVA BRAIN: articles.stream().map(a -> new NewsResult(...)).toList()
        news_results = [
            NewsResult(
                headline  = a.headline,
                source    = a.source,
                published = a.published,
                sentiment = a.sentiment,
                url       = a.url
            )
            for a in articles
        ]

        result[ticker] = StockResult(
            price     = snap.format_price(),
            exchange  = snap.exchange,
            technical = tech,      # Could be None if technical analysis failed
            news      = news_results
        )

    return result
