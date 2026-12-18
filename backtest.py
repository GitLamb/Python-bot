"""Backtester: replay past prices and see how each strategy would have done.

Run:  python backtest.py
      python backtest.py --offline            (use the saved data file, no internet)
      python backtest.py --exchange kraken --symbol BTC/USD
"""
import argparse

import pandas as pd

from data import get_prices
from strategies import STRATEGIES

FEE = 0.001  # 0.1% per buy or sell, typical exchange fee


def run_backtest(df: pd.DataFrame, signal: pd.Series, start_cash=1000.0, fee=FEE) -> dict:
    # Act on the NEXT day's price after a signal, so we never use information we wouldn't have had.
    position = signal.shift(1).fillna(0)
    daily_return = df["close"].pct_change().fillna(0)
    trades = position.diff().abs().fillna(position.iloc[0])
    strat_return = position * daily_return - trades * fee
    equity = start_cash * (1 + strat_return).cumprod()

    drawdown = equity / equity.cummax() - 1
    years = (df.index[-1] - df.index[0]).days / 365.25
    total = equity.iloc[-1] / start_cash - 1

    # Win rate per round-trip trade
    wins, n_trades, entry = 0, 0, None
    for i in range(len(position)):
        if position.iloc[i] == 1 and entry is None:
            entry = equity.iloc[i - 1] if i else start_cash
        elif position.iloc[i] == 0 and entry is not None:
            n_trades += 1
            wins += equity.iloc[i] > entry
            entry = None
    if entry is not None:
        n_trades += 1
        wins += equity.iloc[-1] > entry

    return {
        "final_value": equity.iloc[-1],
        "total_return_%": total * 100,
        "yearly_return_%": ((1 + total) ** (1 / years) - 1) * 100 if years > 0 else float("nan"),
        "worst_drop_%": drawdown.min() * 100,
        "trades": n_trades,
        "win_rate_%": (wins / n_trades * 100) if n_trades else 0,
        "time_in_market_%": position.mean() * 100,
        "equity": equity,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--exchange", default="binance")
    p.add_argument("--symbol", default="BTC/USDT")
    p.add_argument("--timeframe", default="1d")
    p.add_argument("--since", default="2024-01-01")
    p.add_argument("--cash", type=float, default=1000.0)
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()

    df = get_prices(a.exchange, a.symbol, a.timeframe, a.since, a.offline)
    print(f"\nPrices: {df.index[0].date()} to {df.index[-1].date()} ({len(df)} candles), "
          f"{df['close'].iloc[0]:,.0f} -> {df['close'].iloc[-1]:,.0f}")
    print(f"Starting with ${a.cash:,.0f}, fee {FEE*100:.1f}% per trade\n")

    rows = []
    for name, fn in STRATEGIES.items():
        r = run_backtest(df, fn(df), a.cash)
        rows.append({k: v for k, v in r.items() if k != "equity"} | {"strategy": name})
    table = pd.DataFrame(rows).set_index("strategy").round(1)
    print(table.to_string())
    print("\nPast results do not guarantee future results.")


if __name__ == "__main__":
    main()
