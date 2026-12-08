import json
import sys
from collections import deque

STEP_MS = 15 * 60_000
FEE_NUM = 9970
FEE_DEN = 10000
START_BTC = 1_000_000_000_000

BTC = "BTC"
ETH = "ETH"
SOL = "SOL"
RAY = "RAY"

ASSETS = [ETH, SOL, RAY]

BUY_PCT = 20
SELL_PCT = 100

MAX_POSITIONS = 2

COOLDOWN_BARS = 8

HOLD = {"action": "hold"}

btc_balance = START_BTC
positions = {}
pending = {}
candles_history = {asset: deque(maxlen=64) for asset in ASSETS}
last_exit_step = {asset: -100000 for asset in ASSETS}
first_t = None
traded_ever = False

def calc_sum(history, n):
    if len(history) < n:
        return None
    total = sum(int(c["close"]) for c in list(history)[-n:])
    return total

def get_prev_max(history, n):
    if len(history) < n:
        return None
    closed_before_last = [int(c["close"]) for c in list(history)[:-1]]
    if len(closed_before_last) < n:
        return None
    return max(closed_before_last[-n:])

def is_uptrend_asset(asset):
    history = candles_history[asset]
    ma8_sum = calc_sum(history, 8)
    ma32_sum = calc_sum(history, 32)
    if ma8_sum is None or ma32_sum is None:
        return False
    return ma8_sum * 4 >= ma32_sum

def check_breadth_filter():
    uptrend_count = sum(1 for asset in ASSETS if is_uptrend_asset(asset))
    return uptrend_count >= 2

def can_buy(asset):
    if asset in positions and positions[asset]["qty"] > 0:
        return False
    held_count = sum(1 for a, p in positions.items() if a != asset and p["qty"] > 0)
    pending_no_pos = sum(1 for a in pending if a not in positions)
    if held_count + pending_no_pos >= MAX_POSITIONS:
        return False
    return True

def check_entry_conditions(asset, close_int, open_int, step):
    history = candles_history[asset]
    if len(history) < 33:
        return False
    ma8_sum = calc_sum(history, 8)
    ma32_sum = calc_sum(history, 32)
    if ma8_sum is None or ma32_sum is None:
        return False
    if not (ma8_sum * 4 >= ma32_sum):
        return False
    prev_max = get_prev_max(history, 32)
    if prev_max is None:
        return False
    if not (close_int * 10000 > prev_max * 10015):
        return False
    history_list = list(history)
    close_16_ago = int(history_list[-17]["close"])
    if not (close_int * 100 >= close_16_ago * 10200):
        return False
    if not (close_int > open_int):
        return False
    if not check_breadth_filter():
        return False
    if step - last_exit_step[asset] < COOLDOWN_BARS:
        return False
    return True

def check_exit_conditions(asset, close_int):
    pos = positions[asset]
    entry_price = pos["entry_price"]
    peak = pos["peak_close"]
    if close_int * 10000 <= entry_price * 9880:
        return True
    if close_int * 10000 <= peak * 9750:
        return True
    return False

two_bar_streak = {asset: 0 for asset in ASSETS}

def check_2bar_exit_streak(asset):
    global two_bar_streak
    history = candles_history[asset]
    if len(history) < 33:
        two_bar_streak[asset] = 0
        return False
    if asset not in positions or positions[asset]["qty"] <= 0:
        two_bar_streak[asset] = 0
        return False
    curr_ma8_sum = calc_sum(history, 8)
    curr_ma32_sum = calc_sum(history, 32)
    if curr_ma8_sum is None or curr_ma32_sum is None:
        two_bar_streak[asset] = 0
        return False
    if curr_ma8_sum * 4 < curr_ma32_sum:
        two_bar_streak[asset] += 1
    else:
        two_bar_streak[asset] = 0
    return two_bar_streak[asset] >= 2

def get_total_holdings():
    total = btc_balance
    for asset, pos in positions.items():
        if pos["qty"] > 0:
            current_close = pos["last_close"]
            pos_value = (pos["qty"] * current_close) // 10**12
            total += pos_value
    return total

def calc_qty_for_buy(spend, open_int):
    qty = (spend * FEE_NUM * 10**12) // (FEE_DEN * open_int)
    return qty

def check_fallback_conditions(asset, close_int, open_int, step):
    global traded_ever
    if traded_ever:
        return False
    if step < 240:
        return False
    if step >= 287:
        return False
    history = candles_history[asset]
    if len(history) < 33:
        return False
    if not can_buy(asset):
        return False
    if step - last_exit_step[asset] < COOLDOWN_BARS:
        return False
    held_count = sum(1 for a, p in positions.items() if a != asset and p["qty"] > 0)
    pending_no_pos = sum(1 for a in pending if a not in positions)
    if held_count + pending_no_pos >= MAX_POSITIONS:
        return False
    if not is_uptrend_asset(asset):
        return False
    if close_int > open_int:
        return True
    return False

current_t = None

def decide(line, is_first):
    global btc_balance, first_t, current_t, traded_ever
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset = c.get("asset")
    t = c.get("t")
    open_ = c.get("open")
    close = c.get("close")
    if not isinstance(asset, str) or not isinstance(t, int):
        return HOLD
    if not (isinstance(open_, str) and open_.isdigit() and isinstance(close, str) and close.isdigit()):
        return HOLD
    if len(open_) > 20 or len(close) > 20:
        return HOLD
    if not open_ or int(open_) <= 0:
        return HOLD
    if first_t is None:
        first_t = t
    open_int = int(open_)
    close_int = int(close)
    history = candles_history[asset]
    
    if asset in pending:
        pend = pending[asset]
        if t == pend["decision_t"] + STEP_MS:
            if pend["side"] == "buy":
                fill_open = pend["fill_open"]
                fill_close = pend["fill_close"]
                if pend["qty"] > 0:
                    positions[asset] = {
                        "qty": pend["qty"],
                        "entry_price": fill_open,
                        "peak_close": max(fill_open, fill_close),
                        "last_close": fill_close,
                        "entry_bar": step - 1
                    }
                    btc_balance -= pend["spend"]
                    traded_ever = True
                del pending[asset]
            else:
                if asset in positions and positions[asset]["qty"] > 0:
                    qty_to_sell = positions[asset]["qty"]
                    fill_open = pend["fill_open"]
                    proceeds = (qty_to_sell * fill_open * FEE_NUM) // (FEE_DEN * 10**12)
                    btc_balance += proceeds
                    global two_bar_streak
                    two_bar_streak[asset] = 0
                if asset in positions:
                    last_exit_step[asset] = pend["decision_step"]
                if asset in pending:
                    del pending[asset]
        else:
            del pending[asset]
    
    history.append(c)
    global current_t
    if current_t is None:
        current_t = t
    step = (t - first_t) // 900000
    
    pos = positions.get(asset, {})
    if pos.get("qty", 0) > 0:
        pos["peak_close"] = max(pos.get("peak_close", close_int), close_int)
        pos["last_close"] = close_int
        if check_exit_conditions(asset, close_int):
            qty_to_sell = positions[asset]["qty"]
            pending[asset] = {
                "side": "sell",
                "decision_t": t,
                "decision_step": step,
                "fill_open": open_int,
                "qty": qty_to_sell
            }
            return {"action": "sell", "pct": SELL_PCT}
        if check_2bar_exit_streak(asset):
            qty_to_sell = positions[asset]["qty"]
            pending[asset] = {
                "side": "sell",
                "decision_t": t,
                "decision_step": step,
                "fill_open": open_int,
                "qty": qty_to_sell
            }
            return {"action": "sell", "pct": SELL_PCT}
    if pos.get("qty", 0) > 0:
        return HOLD
    if not can_buy(asset):
        return HOLD
    total = get_total_holdings()
    spend = (total * BUY_PCT) // 100
    qty = calc_qty_for_buy(spend, open_int)
    if qty <= 0:
        return HOLD
    pending[asset] = {
        "side": "buy",
        "decision_t": t,
        "decision_step": step,
        "fill_open": open_int,
        "fill_close": close_int,
        "spend": spend,
        "qty": qty
    }
    if check_entry_conditions(asset, close_int, open_int, step):
        return {"action": "buy", "pct": BUY_PCT}
    if check_fallback_conditions(asset, close_int, open_int, step):
        return {"action": "buy", "pct": BUY_PCT}
    return HOLD

def main():
    for line in sys.stdin:
        line = line.rstrip('\r\n')
        if line:
            result = decide(line, False)
            sys.stdout.write(json.dumps(result, separators=(",", ":")) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()