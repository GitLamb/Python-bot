"""Getting price data.

Uses ccxt to download public candles from an exchange (no API keys needed).
If the download fails, falls back to the CSV saved in data/.
"""
import os
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SAVED_CSV = os.path.join(HERE, "data", "BTC-USD_1d.csv")


def fetch_ohlcv(exchange_id="binance", symbol="BTC/USDT", timeframe="1d", since="2024-01-01", limit=None) -> pd.DataFrame:
    """Download candles (open/high/low/close/volume) from an exchange's public API."""
    import ccxt

    exchange = getattr(ccxt, exchange_id)({"enableRateLimit": True})
    since_ms = exchange.parse8601(f"{since}T00:00:00Z")
    rows = []
    while True:
        batch = exchange.fetch_ohlcv(symbol, timeframe, since=since_ms, limit=1000)
        if not batch:
            break
        rows += batch
        since_ms = batch[-1][0] + 1
        if len(batch) < 2 or (limit and len(rows) >= limit):
            break
        time.sleep(exchange.rateLimit / 1000)
    df = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    df = df.drop_duplicates("timestamp").set_index("timestamp")
    return df.iloc[:-1]  # drop the candle that is still forming


def load_saved() -> pd.DataFrame:
    df = pd.read_csv(SAVED_CSV, parse_dates=["timestamp"]).set_index("timestamp")
    return df.astype(float)


def get_prices(exchange_id="binance", symbol="BTC/USDT", timeframe="1d", since="2024-01-01", offline=False) -> pd.DataFrame:
    if not offline:
        try:
            return fetch_ohlcv(exchange_id, symbol, timeframe, since)
        except Exception as e:  # no internet, exchange blocked in your country, etc.
            print(f"Could not download from {exchange_id} ({type(e).__name__}). Using saved BTC-USD daily data instead.")
    df = load_saved()
    return df[df.index >= since]
