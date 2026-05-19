from dataclasses import dataclass
from typing import TypedDict

# ─── Raw API Data (untrusted) ────────────────────────────────────────
#  What yahoo gives us is messy and unstructured
class RawStockData(TypedDict):
    symbol: str
    regularMarketPrice: float
    regularMarketChangePercent: float
    currency: str

# What our system works with is clean and structureddata 
@dataclass
class StockSnapshot:
    symbol: str
    price: float
    change_pct: float
    currency: str
    exchange: str # NSE, BSE, BO, NASDAQ, NYSE, etc.

    def is_indian(self) ->bool:
        return self.exchange in ["NSE", "BSE"]
    
    def format_price(self) -> str:
        symol = "₹" if self.is_indian() else "$"
        return f"{symol}{self.price:,.2f} ({self.change_pct:.2f}%)"
    

@dataclass
class TechnicalSignal:
    symbol:   str
    rsi:      float
    macd:     str      # "Bullish" | "Bearish" | "Neutral"
    ma50:     float
    ma200:    float
    signal:   str      # "Watch" | "Overbought" | "Oversold" | "Avoid"
    reason:   str      # Human readable explanation

    def emoji(self)->str:
        if self.signal == "Watch":      return "✅"
        if self.signal == "Overbought": return "⚠️"
        if self.signal == "Oversold":   return "🔵"
        return "❌"

