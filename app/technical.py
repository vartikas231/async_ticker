# app/technical.py
import yfinance as yf          # type: ignore[import-untyped]
import pandas_ta as ta         # type: ignore[import-untyped]
import pandas as pd            # type: ignore[import-untyped]
from models import TechnicalSignal
from typing import Generator


def analyze_technicals(
    *tickers: str,
    period: str = "6mo"
) -> Generator[TechnicalSignal, None, None]:
    """
    Generator — yields one TechnicalSignal at a time.
    Memory efficient — doesn't load all tickers at once.

    Usage:
        for signal in analyze_technicals("AAPL", "TCS.NS"):
            print(signal)
    """
    for ticker in tickers:
        try:
            # Fetch historical data
            df: pd.DataFrame = yf.download(
                ticker,
                period=period,
                progress=False,
                auto_adjust=True
            )

            if df.empty:
                print(f"⚠️  No data for {ticker}")
                continue

            # Flatten columns if multi-index (yfinance quirk)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            # ── RSI ────────────────────────────────────────────────
            rsi_series = ta.rsi(df["Close"], length=14)
            rsi = round(float(rsi_series.iloc[-1]), 2)

            # ── MACD ───────────────────────────────────────────────
            macd_df    = ta.macd(df["Close"])
            macd_line  = float(macd_df["MACD_12_26_9"].iloc[-1])
            signal_line = float(macd_df["MACDs_12_26_9"].iloc[-1])

            if macd_line > signal_line:
                macd_signal = "Bullish"
            elif macd_line < signal_line:
                macd_signal = "Bearish"
            else:
                macd_signal = "Neutral"

            # ── Moving Averages ────────────────────────────────────
            ma50  = round(float(df["Close"].rolling(50).mean().iloc[-1]), 2)
            ma200 = round(float(df["Close"].rolling(200).mean().iloc[-1]), 2)

            # ── Final Signal Logic ─────────────────────────────────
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
            print(f"⚠️  Technical analysis failed for {ticker}: {e}")