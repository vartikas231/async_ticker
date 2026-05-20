# app/models.py
# =============================================================================
# DATA MODELS — The "Shapes" of our data
# =============================================================================
# WHY THIS FILE EXISTS:
#   Every piece of data in our system has a "shape" — a defined structure.
#   This file defines those shapes using two Python tools:
#   1. TypedDict  — for RAW data coming FROM external APIs (we don't control it)
#   2. Dataclass  — for CLEAN data our system works with internally
#
# LANGCHAIN CONNECTION:
#   In LangChain, every piece of data passed between agents has a defined shape.
#   LangGraph uses a "State" object — which is exactly like our Dataclass below.
#   You are already learning the core pattern of LangGraph right here.
#
# JAVA BRAIN:
#   TypedDict  = interface (describes shape, no behavior)
#   Dataclass  = Record/POJO (data + methods, like a DTO)
# =============================================================================

# 'dataclass' is a decorator that auto-generates __init__, __repr__, __eq__
# Without @dataclass you'd write:
#   def __init__(self, symbol, price, ...):
#       self.symbol = symbol  ... etc
# @dataclass does all that for free
from dataclasses import dataclass

# TypedDict lets us define the "shape" of a dictionary
# Normal dict in Python: {"key": "value"} — no type info, mypy can't check it
# TypedDict:             class MyDict(TypedDict): key: str — mypy CAN check it
from typing import TypedDict


# =============================================================================
# RAW DATA MODEL — What Yahoo Finance gives us
# =============================================================================
# TypedDict = "this dictionary MUST have these exact keys with these types"
# We use TypedDict here because:
#   - This data comes FROM an external API
#   - We don't control its structure
#   - We just want mypy to know what keys to expect
#
# LANGCHAIN CONNECTION:
#   When LangChain tools return data from external APIs (like a search tool),
#   that raw response is typed exactly like this — a TypedDict describing
#   what the API promises to return.
class RawStockData(TypedDict):
    symbol:                     str    # e.g. "AAPL" or "TCS.NS"
    regularMarketPrice:         float  # current price in local currency
    regularMarketChangePercent: float  # % change today e.g. 1.24
    currency:                   str    # "USD" or "INR"


# =============================================================================
# CLEAN DATA MODEL — What OUR system works with
# =============================================================================
# @dataclass is a decorator (we'll build our own in Sprint 6)
# It auto-generates:
#   __init__     → so you can do StockSnapshot(symbol="AAPL", price=299.0, ...)
#   __repr__     → so print(snapshot) shows something readable
#   __eq__       → so you can compare two snapshots with ==
#
# LANGCHAIN CONNECTION:
#   In LangGraph, the "State" object passed between nodes is a dataclass.
#   Each node receives state, modifies it, returns it.
#   Your StockSnapshot IS a LangGraph state — just without the graph yet.
#
# JAVA BRAIN:
#   @dataclass = @Builder + @Getter + @AllArgsConstructor in Lombok
@dataclass
class StockSnapshot:
    # These are the fields — notice the type hints (str, float)
    # Type hints are NOT enforced at runtime in Python (unlike Java)
    # But mypy uses them to catch bugs at "compile time"
    symbol:     str    # e.g. "AAPL" or "TCS.NS"
    price:      float  # current price
    change_pct: float  # % change today
    currency:   str    # "USD" or "INR"
    exchange:   str    # "NSE" | "BSE" | "NASDAQ" | "NYSE"

    # This is an INSTANCE METHOD — 'self' is like 'this' in Java
    # -> bool means this function returns a boolean
    def is_indian(self) -> bool:
        # 'in' operator checks if value exists in a tuple/list
        # ("NSE", "BSE") is a tuple — like an immutable list
        return self.exchange in ("NSE", "BSE")

    def format_price(self) -> str:
        # Ternary operator in Python:
        # value_if_true if condition else value_if_false
        # Java equivalent: condition ? value_if_true : value_if_false
        symbol = "₹" if self.is_indian() else "$"

        # f-string formatting:
        # :,.2f means: comma separator, 2 decimal places, float
        # :+.2f means: always show + or - sign, 2 decimal places
        # Example: 3921.5 → "₹3,921.50"
        return f"{symbol}{self.price:,.2f} ({self.change_pct:+.2f}%)"


# =============================================================================
# TECHNICAL ANALYSIS MODEL — RSI, MACD, Moving Averages result
# =============================================================================
# This dataclass holds the OUTPUT of our technical analysis.
# One TechnicalSignal object = one stock's complete technical picture.
#
# LANGCHAIN CONNECTION:
#   In LangChain, tool outputs are structured objects like this.
#   When you build a "Stock Analysis Tool" for an agent, it returns
#   a TechnicalSignal — the agent reads it and decides what to do next.
@dataclass
class TechnicalSignal:
    symbol:   str    # which stock this belongs to
    rsi:      float  # Relative Strength Index (0-100)
                     # >70 = overbought (too expensive, might drop)
                     # <30 = oversold (too cheap, might bounce)
    macd:     str    # "Bullish" | "Bearish" | "Neutral"
                     # Measures momentum direction
    ma50:     float  # 50-day Moving Average (short term trend)
    ma200:    float  # 200-day Moving Average (long term trend)
    signal:   str    # Our final verdict: "Watch" | "Overbought" | "Oversold" | "Avoid"
    reason:   str    # Human readable explanation e.g. "RSI 72.48 — too hot"

    def emoji(self) -> str:
        # Dictionary-style conditional using if/elif/else
        # We return different emojis based on the signal
        if self.signal == "Watch":      return "✅"
        if self.signal == "Overbought": return "⚠️"
        if self.signal == "Oversold":   return "🔵"
        return "❌"  # Default case — "Avoid"
