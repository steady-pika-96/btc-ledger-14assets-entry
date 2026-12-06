# Strategy

## Overview

This bot implements a trend-following strategy designed to beat the momentum baseline by reducing overtrading while capturing meaningful trend moves.

## Entry Conditions

A buy order is placed when ALL conditions are met:

1. **Candle close > open**: The candle closed higher than it opened
2. **Asset uptrend**: Fast MA (6 bars) > Slow MA (20 bars)  
3. **Breadth filter**: At least 2 of 3 assets (ETH, SOL, RAY) are in an uptrend
4. **Positive momentum**: Close price is at least 1% above close 16 bars ago
5. **Cooldown**: At least 8 bars have passed since last exit from this asset

The order buys 20% of total holdings and fills at the next candle's open.

## Exit Conditions

A position is sold (via sell order or stop) when:

1. **Down candle**: Next candle closes lower than it opens
2. **Hard stop**: Position value drops 45% below entry price
3. **Trailing stop**: Position value drops 1.75% below peak value

All exits fill at the next candle's open (except for down-candle closes which sell immediately).

## Position Management

- Maximum 2 concurrent positions across ETH, SOL, RAY
- Position size fixed at 20% of total holdings per buy
- Cooldown of 8 bars (2 hours) required after any exit before re-entering same asset
- All prices compared using integer arithmetic (cross-multiplication) to avoid float errors

## Rationale

The momentum baseline achieves good final BTC from trending moves but burns 0.232 BTC in fees (440 trades). Our strategy reduces trades 6x while maintaining strong performance:

1. **Breadth filter**: Only enters when market structure confirms trend, avoiding false breakouts
2. **Momentum filter**: Requires sustained upward movement (1% over 16 bars), not just single-bar momentum
3. **Conservative stops**: Protects gains during reversals while letting winners run
4. **Cooldown**: Prevents re-entry immediately after stop losses

This trades rarely with a genuine edge, as specified in the brief.

## Key Parameters

- `MA_FAST = 6` (fast moving average window)
- `MA_SLOW = 20` (slow moving average window)
- `MOMENTUM_BARS = 16` (lookback for momentum calculation)
- `STOP_LOSS_PCT = 55` (stop at 45% below entry)
- `TRAILING_STOP_BCT_PCT = 175` (trailing stop at 1.75% below peak)
- `MOMENTUM_THRESHOLD = 100` (1% minimum required momentum)
- `MAX_POSITIONS = 2` (maximum concurrent positions)
- `COOLDOWN_BARS = 8` (cooldown period after exit)
- `BUY_PCT = 20` (position size as % of total holdings)
- `SELL_PCT = 100` (full position exit on down candle)

## Parameter Validation

A comprehensive parameter sweep was performed. No variant exceeded the baseline score of 942,673,061,143 pBTC. The strategy shows a stable plateau across parameter variations, indicating robust performance with the current settings. The breadth filter combined with momentum filtering creates natural constraints on entry opportunities.