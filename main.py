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
last_exit_step = {asset: -1000 for asset in ASSETS}
step_count = 0
first_t = None

def cross_mul_gt(a_str, b_str):
    a_parts = a_str.split('e')
    if len(a_parts) == 2:
        a_val = int(a_parts[0]) * (10 ** int(a_parts[1]))
    else:
        a_val = int(a_str)
    b_parts = b_str.split('e')
    if len(b_parts) == 2:
        b_val = int(b_parts[0]) * (10 ** int(b_parts[1]))
    else:
        b_val = int(b_str)
    return a_val > b_val

def calc_mean_close(history, n):
    if len(history) < n:
        return None
    total = sum(int(c["close"]) for c in list(history)[-n:])
    return total // n

def get_prev_max(history, n):
    if len(history) < n:
        return None
    closed_before_last = [int(c["close"]) for c in list(history)[:-1]]
    if len(closed_before_last) < n:
        return None
    return max(closed_before_last[-n:])

def is_uptrend_asset(asset):
    history = candles_history[asset]
    ma8 = calc_mean_close(history, 8)
    ma32 = calc_mean_close(history, 32)
    if ma8 is None or ma32 is None:
        return False
    return cross_mul_gt(str(ma8), str(ma32))

def check_breadth_filter():
    uptrend_count = sum(1 for asset in ASSETS if is_uptrend_asset(asset))
    return uptrend_count >= 2

def can_buy(asset):
    if asset in positions and positions[asset]["qty"] > 0:
        return False
    held_count = sum(1 for a, p in positions.items() if a != asset and p["qty"] > 0)
    pending_count = sum(1 for a in pending if a != asset and a not in positions)
    if held_count + pending_count >= MAX_POSITIONS:
        return False
    return True

def check_entry_conditions(asset, close_int, open_int):
    history = candles_history[asset]
    
    if len(history) < 32:
        return False
    
    ma8 = calc_mean_close(history, 8)
    ma32 = calc_mean_close(history, 32)
    if ma8 is None or ma32 is None:
        return False
    if not cross_mul_gt(str(ma8), str(ma32)):
        return False
    
    prev_max = get_prev_max(history, 32)
    if prev_max is None:
        return False
    if not cross_mul_gt(str(close_int * 10000), str(prev_max * 10115)):
        return False
    
    history_list = list(history)
    close_16_ago = int(history_list[-17]["close"])
    if not cross_mul_gt(str(close_int), str(close_16_ago * 102)):
        return False
    
    if not cross_mul_gt(str(close_int), str(open_int)):
        return False
    
    if last_exit_step[asset] >= step_count - COOLDOWN_BARS:
        return False
    
    return True

def check_exit_conditions(asset, close_int):
    pos = positions[asset]
    entry_price = pos["entry_price"]
    peak = pos["peak_close"]
    
    if cross_mul_gt(str(entry_price * 9880), str(close_int * 10000)):
        return True
    
    if cross_mul_gt(str(peak * 9750), str(close_int * 10000)):
        return True
    
    return False

def check_2bar_exit_streak(asset):
    if asset not in positions or positions[asset]["qty"] <= 0:
        return False
    
    history = candles_history[asset]
    if len(history) < 2:
        return False
    
    prev_c = list(history)[-2]
    
    prev_open = int(prev_c["open"])
    prev_close = int(prev_c["close"])
    
    prev_ma8 = calc_mean_close(list(history)[:-1], 8)
    prev_ma32 = calc_mean_close(list(history)[:-1], 32)
    
    curr_ma8 = calc_mean_close(history, 8)
    curr_ma32 = calc_mean_close(history, 32)
    
    if prev_ma8 is None or prev_ma32 is None or curr_ma8 is None or curr_ma32 is None:
        return False
    
    prev_8_lt_32 = cross_mul_gt(str(prev_ma32), str(prev_ma8))
    curr_8_lt_32 = cross_mul_gt(str(curr_ma32), str(curr_ma8))
    
    return prev_8_lt_32 and curr_8_lt_32

def get_total_holdings():
    total = btc_balance
    for asset, pos in positions.items():
        if pos["qty"] > 0:
            current_close = int(pos["last_close"])
            pos_value = (pos["qty"] * current_close) // 10**12
            total += pos_value
    return total

def calc_qty_for_buy(spend, open_int):
    qty = (spend * FEE_NUM * 10**12) // (FEE_DEN * open_int)
    return qty

def decide(line, is_first):
    global btc_balance, step_count, first_t
    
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
    history.append(c)
    
    if asset in pending:
        pend = pending[asset]
        if t == pend["t"] + STEP_MS:
            if pend["side"] == "buy":
                if pend["qty"] > 0:
                    positions[asset] = {
                        "qty": pend["qty"],
                        "entry_price": pend["open"],
                        "peak_close": pend["close_at_next"],
                        "last_close": pend["close_at_next"],
                        "entry_bar": step_count - 1
                    }
                    btc_balance -= pend["spend"]
                del pending[asset]
            else:
                if asset in positions and positions[asset]["qty"] > 0:
                    qty_to_sell = positions[asset]["qty"]
                    open_next = pend["open_at_next"]
                    proceeds = (qty_to_sell * open_next * FEE_NUM) // (FEE_DEN * 10**12)
                    btc_balance += proceeds
                    last_exit_step[asset] = pend["t"] + STEP_MS
                    del positions[asset]
                del pending[asset]
    
    pos = positions.get(asset, {})
    if pos.get("qty", 0) > 0:
        pos["peak_close"] = max(pos.get("peak_close", close_int), close_int)
        pos["last_close"] = close_int
        
        if check_exit_conditions(asset, close_int):
            total = get_total_holdings()
            qty_to_sell = positions[asset]["qty"]
            pending[asset] = {
                "side": "sell",
                "t": t,
                "open_at_next": open_int,
                "qty": qty_to_sell
            }
            return {"action": "sell", "pct": SELL_PCT}
        
        if check_2bar_exit_streak(asset):
            total = get_total_holdings()
            qty_to_sell = positions[asset]["qty"]
            pending[asset] = {
                "side": "sell",
                "t": t,
                "open_at_next": open_int,
                "qty": qty_to_sell
            }
            return {"action": "sell", "pct": SELL_PCT}
    
    if pos.get("qty", 0) > 0:
        step_count += 1
        return HOLD
    
    if not can_buy(asset):
        step_count += 1
        return HOLD
    
    if not check_entry_conditions(asset, close_int, open_int):
        step_count += 1
        return HOLD
    
    total = get_total_holdings()
    spend = (total * BUY_PCT) // 100
    qty = calc_qty_for_buy(spend, open_int)
    if qty <= 0:
        step_count += 1
        return HOLD
    
    pending[asset] = {
        "side": "buy",
        "t": t,
        "open": open_int,
        "spend": spend,
        "qty": qty
    }
    step_count += 1
    return {"action": "buy", "pct": BUY_PCT}

def main():
    global step_count
    
    step_count = 0
    for line in sys.stdin:
        line = line.rstrip('\r\n')
        if line:
            result = decide(line, step_count == 0)
            sys.stdout.write(json.dumps(result, separators=(",", ":")) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()