"""Trading strategies.

Each strategy looks at a table of past prices and returns a "signal" column:
    1 = we want to be holding the coin
    0 = we want to be in cash
A signal on a given day only uses prices up to and including that day.
"""
import pandas as pd


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index: 0-100. Low (<30) = sold off hard, high (>70) = ran up hard."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss
    return 100 - 100 / (1 + rs)


def mean_reversion(df: pd.DataFrame, rsi_period=14, buy_below=30, sell_above=55, stop_loss=0.10) -> pd.Series:
    """Buy low, sell high.

    Buy when RSI drops below `buy_below` (price fell a lot, may bounce back).
    Sell when RSI recovers above `sell_above`, or if price falls `stop_loss` (10%) below our entry.
    """
    r = rsi(df["close"], rsi_period)
    signal = []
    holding, entry = False, 0.0
    for price, value in zip(df["close"], r):
        if not holding and value < buy_below:
            holding, entry = True, price
        elif holding and (value > sell_above or price < entry * (1 - stop_loss)):
            holding = False
        signal.append(1 if holding else 0)
    return pd.Series(signal, index=df.index)


def momentum(df: pd.DataFrame, fast=20, slow=50) -> pd.Series:
    """Buy high, sell higher (trend following).

    Hold the coin while the short-term average price (`fast` days) is above
    the long-term average (`slow` days), meaning the trend is up. Go to cash when it crosses below.
    """
    fast_ma = df["close"].rolling(fast).mean()
    slow_ma = df["close"].rolling(slow).mean()
    return (fast_ma > slow_ma).astype(int)


def buy_and_hold(df: pd.DataFrame) -> pd.Series:
    """Benchmark: buy on day one and never sell. A strategy should beat this to be worth running."""
    return pd.Series(1, index=df.index)


STRATEGIES = {
    "mean_reversion": mean_reversion,
    "momentum": momentum,
    "buy_and_hold": buy_and_hold,
}
