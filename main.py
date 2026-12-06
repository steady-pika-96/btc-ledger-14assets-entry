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

MA_FAST = 6
MA_SLOW = 20
MOMENTUM_BARS = 16

STOP_LOSS_PCT = 55
TRAILING_STOP_BCT_PCT = 175

MAX_POSITIONS = 2

COOLDOWN_BARS = 8

HOLD = {"action": "hold"}

btc_balance = START_BTC
positions = {}
pending = {}
candles_history = {asset: deque(maxlen=64) for asset in ASSETS}
last_exit_bar = {asset: -COOLDOWN_BARS for asset in ASSETS}
step_count = 0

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

def calc_simple_ma(history, window):
    if len(history) < window:
        return None
    total = sum(int(c["close"]) for c in list(history)[-window:])
    return total // window

def is_uptrend_asset(asset):
    history = candles_history[asset]
    ma_fast = calc_simple_ma(history, MA_FAST)
    ma_slow = calc_simple_ma(history, MA_SLOW)
    if ma_fast is None or ma_slow is None:
        return False
    if cross_mul_gt(str(ma_fast * 10000), str(ma_slow * 10000)):
        return True
    return False

def check_breadth_filter():
    uptrend_count = sum(1 for asset in ASSETS if is_uptrend_asset(asset))
    return uptrend_count >= 2

def calc_momentum_pct(asset, close_int):
    history = candles_history[asset]
    if len(history) < MOMENTUM_BARS:
        return 100
    base_close = int(list(history)[-MOMENTUM_BARS]["close"])
    if base_close == 0:
        return 100
    diff = close_int - base_close
    return (diff * 10000) // base_close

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

def decide(line):
    global btc_balance, step_count
    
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
    
    open_int = int(open_)
    close_int = int(close)
    
    if asset in pending:
        pend = pending[asset]
        if t == pend["t"] + STEP_MS:
            if pend["side"] == "buy":
                if pend["qty"] > 0:
                    positions[asset] = {
                        "qty": pend["qty"],
                        "entry_price": pend["open"],
                        "peak_close": close_int,
                        "last_close": close_int,
                        "entry_bar": step_count - 1
                    }
                    btc_balance -= pend["spend"]
                del pending[asset]
            else:
                if asset in positions and positions[asset]["qty"] > 0:
                    qty_to_sell = positions[asset]["qty"]
                    proceeds = (qty_to_sell * open_int * FEE_NUM) // (FEE_DEN * 10**12)
                    btc_balance += proceeds
                    del positions[asset]
                del pending[asset]
    
    history = candles_history[asset]
    history.append(c)
    
    if asset in positions:
        pos = positions[asset]
        pos["peak_close"] = max(pos["peak_close"], close_int)
        
        trailing_stop_high = (pos["peak_close"] * (10000 - TRAILING_STOP_BCT_PCT)) // 10000
        stop_loss_high = (pos["entry_price"] * (10000 - STOP_LOSS_PCT)) // 10000
        
        pos_val_at_close = (pos["qty"] * close_int) // 10**12
        pos_val_at_trailing = (pos["qty"] * trailing_stop_high) // 10**12
        pos_val_at_stoploss = (pos["qty"] * stop_loss_high) // 10**12
        
        if cross_mul_gt(str(pos_val_at_close), str(pos_val_at_trailing)) or cross_mul_gt(str(pos_val_at_close), str(pos_val_at_stoploss)):
            qty_to_sell = pos["qty"]
            proceeds = (qty_to_sell * close_int * FEE_NUM) // (FEE_DEN * 10**12)
            btc_balance += proceeds
            del positions[asset]
            last_exit_bar[asset] = step_count
            return {"action": "sell", "pct": SELL_PCT}
    
    held_count = sum(1 for a, p in positions.items() if a != asset and p["qty"] > 0)
    if held_count >= MAX_POSITIONS:
        return HOLD
    
    close_up = cross_mul_gt(str(close_int), str(open_int))
    
    if close_up:
        if asset in positions and positions[asset]["qty"] > 0:
            pass
        elif last_exit_bar.get(asset, -COOLDOWN_BARS) < step_count - COOLDOWN_BARS:
            if check_breadth_filter():
                momentum = calc_momentum_pct(asset, close_int)
                if momentum >= 100:
                    total = get_total_holdings()
                    if total > START_BTC // 100:
                        qty = calc_qty_for_buy((total * BUY_PCT) // 100, open_int)
                        if qty > 0:
                            pending[asset] = {
                                "side": "buy",
                                "t": t,
                                "open": open_int,
                                "spend": (total * BUY_PCT) // 100,
                                "qty": qty
                            }
                            return {"action": "buy", "pct": BUY_PCT}
    elif close_int < open_int:
        if asset in positions and positions[asset]["qty"] > 0:
            total = get_total_holdings()
            return {"action": "sell", "pct": SELL_PCT}
    
    step_count += 1
    return HOLD

def main():
    global step_count
    
    step_count = 0
    for line in sys.stdin:
        line = line.rstrip('\r\n')
        if line:
            result = decide(line)
            sys.stdout.write(json.dumps(result, separators=(",", ":")) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()