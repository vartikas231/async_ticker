# app/api.py
import asyncio
from fastapi         import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic        import BaseModel
from fetcher         import fetch_snapshots
from technical       import analyze_technicals
from news            import fetch_all_news

app = FastAPI(
    title       = "AsyncTicker",
    description = "Real-time financial intelligence for US and Indian stocks",
    version     = "1.0.0"
)

# Allow browser dashboard to call this API later
app.add_middleware(
    CORSMiddleware,
    allow_origins     = ["*"],
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)

# ─── Request / Response Models ────────────────────────────────────────
class AnalyzeRequest(BaseModel):
    tickers: list[str]

class TechnicalResult(BaseModel):
    rsi:    float
    macd:   str
    signal: str
    reason: str
    ma50:   float
    ma200:  float

class NewsResult(BaseModel):
    headline:  str
    source:    str
    published: str
    sentiment: str
    url:       str

class StockResult(BaseModel):
    price:     str
    exchange:  str
    technical: TechnicalResult | None
    news:      list[NewsResult]

# ─── Health Check ─────────────────────────────────────────────────────
@app.get("/")
async def root() -> dict[str, str]:
    return {
        "status":  "running",
        "version": "1.0.0",
        "message": "AsyncTicker is live 🚀"
    }

# ─── Main Endpoint ────────────────────────────────────────────────────
@app.post("/analyze")
async def analyze(
    request: AnalyzeRequest
) -> dict[str, StockResult]:

    if not request.tickers:
        raise HTTPException(
            status_code = 400,
            detail      = "No tickers provided"
        )

    if len(request.tickers) > 10:
        raise HTTPException(
            status_code = 400,
            detail      = "Max 10 tickers per request"
        )

    tickers = request.tickers

    # ── Fetch everything ───────────────────────────────────────────
    # Prices — synchronous (fast enough)
    snapshots   = fetch_snapshots(*tickers)
    snap_map    = {s.symbol: s for s in snapshots}

    # Technicals — synchronous generator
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

    # News — async, all tickers simultaneously
    news_map = await fetch_all_news(*tickers)

    # ── Build response ─────────────────────────────────────────────
    result: dict[str, StockResult] = {}

    for ticker in tickers:
        snap    = snap_map.get(ticker)
        tech    = tech_map.get(ticker)
        articles = news_map.get(ticker, [])

        if not snap:
            continue

        result[ticker] = StockResult(
            price    = snap.format_price(),
            exchange = snap.exchange,
            technical = tech,
            news     = [
                NewsResult(
                    headline  = a.headline,
                    source    = a.source,
                    published = a.published,
                    sentiment = a.sentiment,
                    url       = a.url
                )
                for a in articles
            ]
        )

    return result