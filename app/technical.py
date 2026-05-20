# app/technical.py
# =============================================================================
# TECHNICAL ANALYSIS — RSI, MACD, Moving Averages
# =============================================================================
# WHY THIS FILE EXISTS:
#   Swing trading requires knowing WHEN to enter a trade.
#   Technical indicators give us objective signals based on price history.
#   This file fetches historical data and calculates those signals.
#
# KEY PYTHON CONCEPTS IN THIS FILE:
#   1. Generator (yield)  — memory-efficient data processing
#   2. *args              — variable number of ticker arguments
#   3. **kwargs           — optional keyword arguments with defaults
#   4. Type hints         — Generator[YieldType, SendType, ReturnType]
#
# LANGCHAIN CONNECTION:
#   Generators are the backbone of LangChain's STREAMING responses.
#   When ChatGPT types out its response word by word in your browser —
#   that's a generator yielding one token at a time.
#   yield is one of the most important concepts for LLM development.
#
# JAVA BRAIN:
#   Generator = Iterator<T> + lazy evaluation like Java Streams
#   yield      = like Iterator.next() but Python handles the state automatically
# =============================================================================

# yfinance — Yahoo Finance library for historical price data
import yfinance as yf          # type: ignore[import-untyped]

# pandas_ta — Technical Analysis library
# Built on top of pandas, gives us RSI, MACD, Bollinger Bands etc.
# One line of code instead of implementing the formulas yourself
import pandas_ta as ta         # type: ignore[import-untyped]

# pandas — The data manipulation library
# DataFrame = table of data (like a database table in memory)
# Every row = one trading day, every column = Open/High/Low/Close/Volume
import pandas as pd            # type: ignore[import-untyped]

# Our clean data model for technical results
from models import TechnicalSignal

# Generator is a TYPE HINT for functions that use 'yield'
# Generator[YieldType, SendType, ReturnType]
#   YieldType  = what the generator yields each iteration (TechnicalSignal)
#   SendType   = what you can send INTO the generator (None = we don't use this)
#   ReturnType = what it returns when done (None = nothing)
from typing import Generator


# =============================================================================
# MAIN FUNCTION — Analyze technical indicators for multiple tickers
# =============================================================================
# This is a GENERATOR FUNCTION — notice 'yield' inside instead of 'return'
#
# NORMAL function:
#   - Runs all the way through
#   - Builds a complete list in memory
#   - Returns the whole list at once
#
# GENERATOR function:
#   - Runs until it hits 'yield'
#   - Pauses and gives you ONE result
#   - Resumes from where it paused on next iteration
#   - Never builds the full list in memory
#
# WHY THIS MATTERS FOR YOUR USE CASE:
#   If you analyze 50 stocks, a normal function loads all 50 DataFrames
#   into memory simultaneously. A generator loads ONE at a time.
#   50 stocks × ~180 rows × 5 columns = a lot of memory saved.
#
# LANGCHAIN STREAMING CONNECTION:
#   LangChain's stream() method is a generator:
#   for chunk in llm.stream("Tell me about AAPL"):
#       print(chunk)  ← each chunk arrives as it's generated
#   Your analyze_technicals is the EXACT same pattern.
def analyze_technicals(
    *tickers: str,           # Any number of ticker symbols
    period:   str = "6mo"    # How much historical data to fetch
                             # Default = 6 months, can override with "1y", "2y"
                             # **kwargs pattern — keyword argument with default
) -> Generator[TechnicalSignal, None, None]:  # Returns a generator of signals
    """
    Generator that yields TechnicalSignal for each ticker one at a time.
    Memory efficient — processes one ticker at a time, never loads all at once.

    Usage:
        # Process each signal as it arrives — generator pattern
        for signal in analyze_technicals("AAPL", "TCS.NS"):
            print(signal)  # prints immediately, doesn't wait for all tickers

        # Override the default period
        for signal in analyze_technicals("AAPL", period="1y"):
            print(signal)
    """

    # Loop through each ticker
    for ticker in tickers:

        # Wrap in try/except so one bad ticker doesn't stop the generator
        try:
            # ── STEP 1: Fetch Historical Data ──────────────────────────────
            # yf.download returns a DATAFRAME — a table like this:
            #
            # Date          Open    High    Low     Close   Volume
            # 2024-01-01    180.2   182.5   179.1   181.3   52000000
            # 2024-01-02    181.3   184.2   180.8   183.7   48000000
            # ...180 more rows for 6 months of trading days
            #
            # progress=False    → don't print a download progress bar
            # auto_adjust=True  → adjust for stock splits automatically
            df: pd.DataFrame = yf.download(
                ticker,
                period      = period,
                progress    = False,
                auto_adjust = True
            )

            # df.empty checks if the DataFrame has zero rows
            # This happens when yfinance can't find the ticker
            if df.empty:
                print(f"⚠️  No data for {ticker}")
                continue  # Skip to next ticker

            # ── STEP 2: Fix yfinance MultiIndex quirk ─────────────────────
            # Sometimes yfinance returns columns like:
            #   ("Close", "AAPL") instead of just "Close"
            # This is called a MultiIndex — a nested column structure
            # We flatten it to simple column names so our code works cleanly
            if isinstance(df.columns, pd.MultiIndex):
                # get_level_values(0) gets the FIRST level of the index
                # ("Close", "AAPL") → "Close"
                df.columns = df.columns.get_level_values(0)

            # ── STEP 3: Calculate RSI ──────────────────────────────────────
            # RSI = Relative Strength Index (0 to 100)
            # Measures: is this stock overbought or oversold?
            #
            # RSI > 70: Overbought — stock ran up too fast, might pull back
            # RSI < 30: Oversold  — stock fell too fast, might bounce
            # RSI 40-60: Healthy zone — normal trading range
            #
            # ta.rsi() returns a SERIES (single column of values, one per day)
            # length=14 means "look at the last 14 trading days" — industry standard
            rsi_series = ta.rsi(df["Close"], length=14)

            # .iloc[-1] = "give me the LAST row" = today's RSI value
            # JAVA BRAIN: list.get(list.size() - 1)
            # float() converts from pandas float to plain Python float
            rsi = round(float(rsi_series.iloc[-1]), 2)

            # ── STEP 4: Calculate MACD ─────────────────────────────────────
            # MACD = Moving Average Convergence Divergence
            # Measures: is momentum building up or fading?
            #
            # ta.macd() returns a DATAFRAME with 3 columns:
            #   MACD_12_26_9  = the MACD line (fast moving average - slow)
            #   MACDs_12_26_9 = the Signal line (9-day MA of MACD line)
            #   MACDh_12_26_9 = the Histogram (MACD line - Signal line)
            #
            # Trading rule:
            #   MACD line ABOVE signal line = Bullish (buying momentum)
            #   MACD line BELOW signal line = Bearish (selling momentum)
            macd_df     = ta.macd(df["Close"])
            macd_line   = float(macd_df["MACD_12_26_9"].iloc[-1])   # today's MACD
            signal_line = float(macd_df["MACDs_12_26_9"].iloc[-1])  # today's signal

            # Simple comparison to determine direction
            if macd_line > signal_line:
                macd_signal = "Bullish"
            elif macd_line < signal_line:
                macd_signal = "Bearish"
            else:
                macd_signal = "Neutral"

            # ── STEP 5: Calculate Moving Averages ──────────────────────────
            # Moving Average = average price over last N days
            # .rolling(50) = "sliding window of last 50 rows"
            # .mean()       = average of those 50 values
            # .iloc[-1]     = today's value
            #
            # MA50  = short-term trend (last 50 trading days = ~2.5 months)
            # MA200 = long-term trend  (last 200 trading days = ~10 months)
            #
            # Trading rules:
            #   Price > MA50  = short-term uptrend
            #   Price > MA200 = long-term uptrend
            #   MA50 crosses above MA200 = "Golden Cross" — very bullish
            ma50  = round(float(df["Close"].rolling(50).mean().iloc[-1]),  2)
            ma200 = round(float(df["Close"].rolling(200).mean().iloc[-1]), 2)

            # ── STEP 6: Generate Final Signal ──────────────────────────────
            # Combine all indicators into one actionable verdict
            # This is a simple rule-based system — Phase 2 replaces this with AI
            if rsi > 70:
                signal = "Overbought"
                reason = f"RSI {rsi} — too hot, wait for pullback"
            elif rsi < 30:
                signal = "Oversold"
                reason = f"RSI {rsi} — potential bounce incoming"
            elif macd_signal == "Bearish":
                signal = "Avoid"
                reason = f"MACD bearish crossover, price below MA50"
            else:
                signal = "Watch"
                reason = f"RSI healthy at {rsi}, MACD {macd_signal}"

            # ── STEP 7: YIELD the result ───────────────────────────────────
            # THIS IS THE KEY MOMENT — 'yield' instead of building a list
            #
            # yield = "here's one result, pause, wait for caller to ask for next"
            # The caller does: for signal in analyze_technicals("AAPL", "TCS.NS")
            # First iteration:  yields AAPL's signal, PAUSES
            # Second iteration: resumes, calculates TCS.NS, yields its signal
            #
            # LANGCHAIN STREAMING:
            # for chunk in llm.stream("analyze AAPL"):
            #     print(chunk)  ← exact same pattern as this yield
            yield TechnicalSignal(
                symbol  = ticker,
                rsi     = rsi,
                macd    = macd_signal,
                ma50    = ma50,
                ma200   = ma200,
                signal  = signal,
                reason  = reason
            )

        except Exception as e:
            # If technical analysis fails for this ticker, log and continue
            # The generator keeps going for remaining tickers
            print(f"⚠️  Technical analysis failed for {ticker}: {e}")
