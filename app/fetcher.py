# app/fetcher.py
# =============================================================================
# PRICE FETCHER — Gets live stock prices from Yahoo Finance
# =============================================================================
# WHY THIS FILE EXISTS:
#   This file has ONE job — fetch live prices for any list of tickers.
#   US stocks (AAPL) and Indian stocks (TCS.NS) both work here.
#
# KEY PYTHON CONCEPTS IN THIS FILE:
#   1. *args          — accept variable number of arguments
#   2. Type hints     — list[StockSnapshot] tells mypy what we return
#   3. try/except     — handle errors gracefully (like try/catch in Java)
#   4. f-strings      — template strings like String.format() in Java
#
# LANGCHAIN CONNECTION:
#   This function becomes a LangChain "Tool" in Phase 2.
#   An agent will call fetch_snapshots("AAPL", "TCS.NS") automatically
#   when it needs price data — the same function, zero changes needed.
# =============================================================================

# yfinance = Yahoo Finance Python library
# It gives us free stock data — no API key needed
# type: ignore[import-untyped] tells mypy to trust this library
# even though it doesn't have type hints built in
import yfinance as yf  # type: ignore[import-untyped]

# Importing our clean data model from models.py
# This is a RELATIVE import — models.py is in the same folder
from models import StockSnapshot


# =============================================================================
# HELPER FUNCTION 1 — Detect which exchange a ticker belongs to
# =============================================================================
# Pure function — no side effects, same input always gives same output
# JAVA BRAIN: static utility method
def get_exchange(symbol: str) -> str:
    # str.contains() in Java = 'in' operator in Python
    # ".NS" in "TCS.NS" → True
    # ".NS" in "AAPL"   → False
    if ".NS" in symbol:
        return "NSE"    # National Stock Exchange — India
    elif ".BO" in symbol:
        return "BSE"    # Bombay Stock Exchange — India
    return "NASDAQ"     # Default — US stock


# =============================================================================
# HELPER FUNCTION 2 — Detect currency from ticker
# =============================================================================
def get_currency(symbol: str) -> str:
    # Indian stocks trade in INR (Indian Rupee)
    # US stocks trade in USD (US Dollar)
    # 'or' in Python = || in Java
    if ".NS" in symbol or ".BO" in symbol:
        return "INR"
    return "USD"


# =============================================================================
# MAIN FUNCTION — Fetch prices for multiple tickers
# =============================================================================
# *tickers is Python's "varargs" — like String... in Java
# It means: accept ANY number of string arguments
#
# Examples of how this gets called:
#   fetch_snapshots("AAPL")
#   fetch_snapshots("AAPL", "NVDA")
#   fetch_snapshots("AAPL", "TCS.NS", "RELIANCE.NS", "NVDA", "HDFCBANK.NS")
#
# Inside the function, 'tickers' becomes a TUPLE of strings:
#   ("AAPL", "TCS.NS", "RELIANCE.NS")
#
# LANGCHAIN CONNECTION:
#   LangChain tools use the same *args pattern.
#   When an agent decides to fetch prices, it calls this exact function.
def fetch_snapshots(*tickers: str) -> list[StockSnapshot]:
    """
    Fetches live prices for any number of US or Indian stock tickers.

    Args:
        *tickers: Any number of ticker symbols e.g. "AAPL", "TCS.NS"

    Returns:
        list[StockSnapshot]: Clean, typed price objects for each ticker

    DOCSTRINGS in Python = Javadoc comments
    They appear in IDE tooltips and auto-generated documentation.
    """

    # Initialize empty list — we'll append to this as we fetch each ticker
    # list[StockSnapshot] is the TYPE HINT — tells mypy what this list contains
    # JAVA BRAIN: List<StockSnapshot> snapshots = new ArrayList<>();
    snapshots: list[StockSnapshot] = []

    # Loop through each ticker — 'for' loop works same as Java enhanced for loop
    # JAVA BRAIN: for (String ticker : tickers)
    for ticker in tickers:

        # Define defaults BEFORE the try block
        # Why? mypy strict mode requires variables to be defined
        # before they're used, even inside try/except blocks
        price:      float = 0.0
        change_pct: float = 0.0

        # try/except = try/catch in Java
        # We wrap each fetch in its own try/except so ONE failing ticker
        # doesn't crash the entire loop — other tickers still process
        try:
            # yf.Ticker creates a Ticker object for this symbol
            # Like: new Ticker(symbol) in Java
            data = yf.Ticker(ticker)

            # fast_info is a lightweight property — much faster than .info
            # It gives us just the essential price data
            info = data.fast_info

            # float() converts to Python float (like (float) cast in Java)
            # round(value, 2) rounds to 2 decimal places
            price      = round(float(info.last_price),    2)
            prev_close = round(float(info.previous_close), 2)

            # Calculate % change from yesterday's close to today's price
            # Formula: ((current - previous) / previous) * 100
            change_pct = round(((price - prev_close) / prev_close) * 100, 2)

        except Exception as e:
            # 'e' is the exception object — like 'e' in Java catch(Exception e)
            # f-string lets us embed variables directly: f"text {variable} text"
            print(f"⚠️  Could not fetch {ticker}: {e}")

            # 'continue' skips to the next loop iteration
            # So if fetch fails, we don't append broken data
            # JAVA BRAIN: continue; in a for loop
            continue

        # Build a clean StockSnapshot object with the fetched data
        # Notice we call get_currency() and get_exchange() here —
        # this keeps the logic separated and easy to test
        snapshots.append(StockSnapshot(
            symbol     = ticker,
            price      = price,
            change_pct = change_pct,
            currency   = get_currency(ticker),
            exchange   = get_exchange(ticker)
        ))

    # Return the completed list of snapshots
    # If all tickers failed, this returns an empty list []
    return snapshots
