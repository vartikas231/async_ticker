# app/analyzer.py

from models import StockSnapshot


class FinancialAnalyzer:
    """
    Core engine for AsyncTicker.
    US stocks: AAPL, MSFT, NVDA
    Indian stocks: TCS.NS, RELIANCE.NS, HDFCBANK.NS
    """

    def __init__(self, tickers: list[str]) -> None:
        self.tickers = tickers

    def describe(self) -> str:
        us     = [t for t in self.tickers if ".NS" not in t and ".BO" not in t]
        indian = [t for t in self.tickers if ".NS" in t or ".BO" in t]
        return (
            f"Tracking {len(self.tickers)} stocks — "
            f"{len(us)} US | {len(indian)} Indian"
        )
    
    def make_snapshot(self,symbol:str,price:float,change_pct:float,currency:str) -> StockSnapshot:
        if ".NS" in symbol:
            exchange = "NSE"
        elif ".BO" in symbol:
            exchange = "BSE"
        else:
            exchange = "US"
        return StockSnapshot(symbol=symbol,price=price,change_pct=change_pct,currency=currency,exchange=exchange)