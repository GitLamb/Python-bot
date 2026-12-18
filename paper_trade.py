"""Paper trading: run a strategy on live prices with pretend money.

No API keys and no real orders. Every check, it downloads the latest public
candles, asks the strategy whether to hold or not, and records a pretend
buy or sell in paper_state.json. Stop it any time with Ctrl+C; it picks up
where it left off next time.

Run:  python paper_trade.py --strategy momentum
      python paper_trade.py --strategy mean_reversion --timeframe 1h --every 3600
"""
import argparse
import json
import os
import time
from datetime import datetime, timezone

from data import fetch_ohlcv
from strategies import STRATEGIES

FEE = 0.001
HERE = os.path.dirname(os.path.abspath(__file__))


def load_state(path, cash):
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {"cash": cash, "coins": 0.0, "trades": []}


def save_state(path, state):
    with open(path, "w") as f:
        json.dump(state, f, indent=2)


def step(args, state):
    df = fetch_ohlcv(args.exchange, args.symbol, args.timeframe, since=args.warmup_since)
    want_to_hold = STRATEGIES[args.strategy](df).iloc[-1] == 1
    price = float(df["close"].iloc[-1])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    if want_to_hold and state["coins"] == 0:
        state["coins"] = state["cash"] * (1 - FEE) / price
        state["trades"].append({"time": now, "side": "BUY", "price": price, "spent": state["cash"]})
        state["cash"] = 0.0
        print(f"{now}  PAPER BUY  {state['coins']:.6f} at {price:,.2f}")
    elif not want_to_hold and state["coins"] > 0:
        state["cash"] = state["coins"] * price * (1 - FEE)
        state["trades"].append({"time": now, "side": "SELL", "price": price, "received": state["cash"]})
        state["coins"] = 0.0
        print(f"{now}  PAPER SELL at {price:,.2f}")

    value = state["cash"] + state["coins"] * price
    print(f"{now}  price {price:,.2f}  holding={'yes' if state['coins'] else 'no'}  "
          f"pretend account value ${value:,.2f}")
    return state


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--strategy", choices=list(STRATEGIES), default="momentum")
    p.add_argument("--exchange", default="binance")
    p.add_argument("--symbol", default="BTC/USDT")
    p.add_argument("--timeframe", default="1d", help="candle size the strategy looks at: 1h, 4h, 1d ...")
    p.add_argument("--every", type=int, default=3600, help="seconds between checks")
    p.add_argument("--cash", type=float, default=1000.0, help="pretend starting money")
    p.add_argument("--once", action="store_true", help="check one time and exit")
    a = p.parse_args()
    # Enough history for the slowest indicator (50 candles) plus margin.
    seconds = {"m": 60, "h": 3600, "d": 86400}[a.timeframe[-1]] * int(a.timeframe[:-1])
    a.warmup_since = datetime.fromtimestamp(time.time() - seconds * 200, timezone.utc).strftime("%Y-%m-%d")

    path = os.path.join(HERE, f"paper_state_{a.strategy}.json")
    state = load_state(path, a.cash)
    print(f"Paper trading {a.symbol} on {a.exchange} with '{a.strategy}'. Ctrl+C to stop.")
    while True:
        try:
            state = step(a, state)
            save_state(path, state)
        except Exception as e:
            print(f"Check failed ({type(e).__name__}: {e}); will retry.")
        if a.once:
            break
        time.sleep(a.every)


if __name__ == "__main__":
    main()
