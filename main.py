"""Deterministic integer-only trend bot for the BTC ledger line protocol."""

import json
import sys
from collections import deque

STEP_MS = 15 * 60_000
COOLDOWN_MS = 8 * STEP_MS
MAX_POSITIONS = 2
BUY_PCT = 20
SELL_PCT = 100
BREADTH_ASSETS = ("ETH", "SOL", "RAY")
HOLD = {"action": "hold"}

histories = {}
positions = {}
pending = {}
last_exit = {}
exit_streak = {}
first_t = None
traded_ever = False


def history_for(asset):
    if asset not in histories:
        histories[asset] = deque(maxlen=64)
        exit_streak[asset] = 0
    return histories[asset]


def trend_up(history):
    if len(history) < 32:
        return False
    values = list(history)
    return sum(values[-8:]) * 4 > sum(values[-32:])


def breadth_ok():
    count = 0
    for asset in BREADTH_ASSETS:
        history = histories.get(asset)
        if history is not None and trend_up(history):
            count += 1
    return count >= 2


def active_position_count():
    held = len(positions)
    pending_buys = sum(1 for order in pending.values() if order["side"] == "buy")
    return held + pending_buys


def can_buy(asset, t):
    if asset in positions or asset in pending:
        return False
    if active_position_count() >= MAX_POSITIONS:
        return False
    exit_t = last_exit.get(asset)
    return exit_t is None or t - exit_t >= COOLDOWN_MS


PRICE_SCALE = 10_000
MOMENTUM_THRESHOLD = 10_200  # At least 2% over the close 16 bars earlier.
BREAKOUT_THRESHOLD = 10_015  # Strictly more than 0.15% over the prior 32-bar high.


def standard_entry(asset, close, open_, t):
    history = histories[asset]
    values = list(history)
    if not trend_up(history):
        return False
    if close * PRICE_SCALE < values[-17] * MOMENTUM_THRESHOLD:
        return False
    if close * PRICE_SCALE <= max(values[-33:-1]) * BREAKOUT_THRESHOLD:
        return False
    if not breadth_ok():
        return False
    return close > open_


def fallback_entry(asset, close, open_, step):
    if traded_ever or not 240 <= step <= 286 or close <= open_:
        return False
    return step >= 280 or trend_up(histories[asset])


def resolve_pending(asset, t, open_, close):
    global traded_ever

    order = pending.pop(asset, None)
    if order is None or t != order["decision_t"] + STEP_MS:
        return

    if order["side"] == "buy":
        positions[asset] = {
            "entry_price": open_,
            "peak": max(open_, close),
        }
        exit_streak[asset] = 0
        traded_ever = True
    else:
        positions.pop(asset, None)
        last_exit[asset] = t
        exit_streak[asset] = 0


STOP_THRESHOLD = 9_880  # Close at or below entry - 1.2%.
TRAILING_THRESHOLD = 9_750  # Close at or below peak - 2.5%.


def held_exit(asset, close):
    position = positions[asset]
    if close * PRICE_SCALE <= position["entry_price"] * STOP_THRESHOLD:
        return True
    if close * PRICE_SCALE <= position["peak"] * TRAILING_THRESHOLD:
        return True

    history = histories[asset]
    values = list(history)
    if sum(values[-8:]) * 4 < sum(values[-32:]):
        exit_streak[asset] += 1
    else:
        exit_streak[asset] = 0
    return exit_streak[asset] >= 2


def decide(line):
    global first_t

    try:
        candle = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(candle, dict):
        return HOLD

    asset = candle.get("asset")
    t = candle.get("t")
    open_text = candle.get("open")
    close_text = candle.get("close")
    if not isinstance(asset, str) or not asset:
        return HOLD
    if not isinstance(t, int) or isinstance(t, bool):
        return HOLD
    if not isinstance(open_text, str) or not isinstance(close_text, str):
        return HOLD
    if not open_text.isascii() or not close_text.isascii():
        return HOLD
    if not open_text.isdigit() or not close_text.isdigit():
        return HOLD
    if len(open_text) > 20 or len(close_text) > 20:
        return HOLD

    open_ = int(open_text)
    close = int(close_text)
    if open_ <= 0 or close <= 0:
        return HOLD
    if first_t is None:
        first_t = t
    step = (t - first_t) // STEP_MS

    resolve_pending(asset, t, open_, close)
    history = history_for(asset)
    history.append(close)
    if asset in positions:
        positions[asset]["peak"] = max(positions[asset]["peak"], close)
    else:
        exit_streak[asset] = 0

    if len(history) <= 32:
        return HOLD

    if asset in positions:
        if held_exit(asset, close):
            pending[asset] = {"side": "sell", "decision_t": t}
            exit_streak[asset] = 0
            return {"action": "sell", "pct": SELL_PCT}
        return HOLD

    if not can_buy(asset, t):
        return HOLD
    if standard_entry(asset, close, open_, t) or fallback_entry(
        asset, close, open_, step
    ):
        pending[asset] = {"side": "buy", "decision_t": t}
        return {"action": "buy", "pct": BUY_PCT}
    return HOLD


def main():
    """Answer every input line, including malformed or empty lines, then exit at EOF."""
    while True:
        raw = sys.stdin.buffer.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        result = decide(line)
        sys.stdout.write(json.dumps(result, separators=(",", ":")) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
