import yfinance as yf
from models import StockSnapshot

def get_exchange(symbol:str)->str:
    if ".NS" in symbol:
        return "NSE";
    elif ".BO" in symbol:
        return "BSE"
    return "NASDAQ";

def get_currency(symbol: str) -> str:
    if ".NS" in symbol or ".BO" in symbol:
        return "INR"
    return "USD"


def fetch_snapshots (*tickers:str) -> list[StockSnapshot]:
    """
    Accepts any number of tickers — US or Indian.
    *args means you can pass 1 ticker or 100, same function.
    
    fetch_snapshots("AAPL")
    fetch_snapshots("AAPL", "TCS.NS", "RELIANCE.NS")
    """
    snapshots : list[StockSnapshot] =[]
    for ticker in tickers:
        try:
            data=yf.Ticker(ticker)
            info=data.fast_info
            price = float(info.last_price)
            prev_close = float (info.previous_close);
            change_pct = ((price-prev_close)/prev_close) *100
        except Exception as e:
            print(f"Could not fetch {ticker}: {e}");
            continue;
        
        snapshots.append(StockSnapshot(
            symbol= ticker,
            price = round(price),
            change_pct = round(change_pct),
            currency=get_currency(ticker),
            exchange=get_exchange(ticker)

        ))
        
    return snapshots

