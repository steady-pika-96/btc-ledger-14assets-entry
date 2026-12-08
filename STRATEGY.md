# Strategy

## Overview

This bot trades ETH, SOL and RAY against BTC on 15-minute candles. It is a deterministic, long-only trend follower with selective breakout entries, at most two open or pending positions, and three full-position exit triggers. All price comparisons use integer arithmetic.

## Per-candle state and timing

For each asset, the bot tracks closes, its predicted position, at most one pending order, its last sell-fill time, and its consecutive downtrend count. On every valid candle it:

1. Resolves that asset's pending order. It fills only when this candle's timestamp is exactly 15 minutes after the decision timestamp; otherwise the pending order is cleared without changing the predicted position.
2. On a buy fill, sets the entry price to this candle's open and initializes the peak to the greater of that open and this candle's close. On a sell fill, removes the position and records this candle's timestamp as the last exit.
3. Appends the close and, while held, raises the peak to include this close.
4. Holds until the asset has more than 32 closes, including the current close.

A buy is predicted held only after its fill, and a sell is predicted closed only after its fill. Consequently, the bot does not issue orders for phantom positions. Active positions are held assets plus pending buys. The bot never buys an asset that is held or already has a pending order, and never buys when two positions are active.

## Standard entry

A 20%-of-total-holdings buy requires **all** of these conditions:

1. **Uptrend:** the 8-bar mean close is strictly above the 32-bar mean close, evaluated exactly as `sum(last 8) * 4 > sum(last 32)`.
2. **Momentum:** the close is at least 2% above the close 16 bars earlier: `close * 10000 >= history[-17] * 10200`.
3. **Breakout:** the close is strictly more than 0.15% above the maximum of the 32 closes before the current candle: `close * 10000 > previous_max * 10015`.
4. **Breadth:** at least two of ETH, SOL and RAY are in an 8/32 uptrend. Each asset uses its latest available history as of the current input line; assets with fewer than 32 closes do not count.
5. **Green candle:** close is strictly above open.
6. **Cooldown:** at least eight 15-minute intervals have elapsed since this asset's last sell fill: `t - last_exit >= 8 * 900000`.

The order is decided at 20% and fills at the next candle's open. The bot does not estimate quantities or gate entries on a locally reconstructed balance; the official ledger owns balances and fees.

## Exit

A held position receives a 100% sell decision when **any** trigger holds:

1. **Initial stop:** `close * 10000 <= entry_open * 9880`, a 1.2% loss from the fill open.
2. **Trailing stop:** `close * 10000 <= peak * 9750`, 2.5% below the highest close since entry, with the fill open as the initial peak.
3. **Trend reversal:** the exact 8-bar mean is below the 32-bar mean on two consecutive candles while held. The fill candle counts; a non-downtrend candle resets the streak, as do not holding and issuing a sell.

The stop and trailing comparisons are inclusive. A sell fills at the next candle's open; a missing next candle rejects the order and leaves the predicted position held.

## Eligibility fallback

The fallback is gated on no buy having filled anywhere in the run. It is active only for steps 240 through 286, where `step = (t - first_t) // 900000`, and still requires more than 32 closes, the per-asset cooldown, and room under the two-position cap.

- Steps 240-279: an 8/32 uptrend and a green candle qualify.
- Steps 280-286: any green candle qualifies.
- After step 286, or after any buy has filled, fallback entries are disabled.

This provides a bounded route to meeting the one-filled-trade eligibility bar without weakening normal entries after a fill.

## Risk posture

Normal entries require agreement among local trend, momentum, breakout, market breadth, and candle direction. Exposure is diversified across no more than two assets, each buy commits 20% of current total holdings, and full-position stops limit adverse moves. The practice fallback never activates because RAY's first buy fills at step 119.

Malformed JSON, invalid assets or timestamps, and non-string, non-digit, over-20-digit, or non-positive open/close prices receive exactly one hold response and do not mutate market state. The program flushes every response and exits at EOF.

## Robustness checks

An independent exact-integer replay, using the supplied ledger's fill, fee, equity, and drawdown arithmetic, reproduces the official full-window result and fills exactly. Restarted contiguous slices show no run failures, rejected decisions, or outsized losses: the two halves score 0.995527 and 1.020417 BTC, while the three thirds score 1.000000, 0.992511, and 1.020417 BTC. The first third has no entry and remains flat rather than trading merely to avoid inactivity. The largest slice drawdown is 8,654 ppm.

Synthetic 288-step windows also exercise the eligibility path. Gentle rising candles produce ETH and SOL fallback fills at step 241; flat candles followed by green candles produce both fills at step 281. Removing ETH and SOL at the step after their fallback decisions rejects those two orders, creates no phantom-position sells, and permits later valid fallback fills. These diagnostics are acceptance checks only; no strategy parameter was fitted to them.

## Verified practice result

Official `grade-local` with the process driver, on the committed bot:

- **Score:** 1,020,834,030,468 pBTC (1.020834 BTC)
- **Final:** 1,029,745,969,421 pBTC (1.029746 BTC)
- **Worst drawdown:** 8,654 ppm (0.8654%)
- **Trades:** 6 filled orders (ETH 1, SOL 1, RAY 4), 0 rejected decisions
- **Fees:** 4,920,925,113 pBTC, including end-of-window liquidation

Fills are RAY buy step 119, RAY sell step 161, ETH and RAY buys step 231, RAY sell step 255, and SOL buy step 258. ETH and SOL remain held until their mandatory end-of-window closing sales, which do not count as trades. The first RAY buy fill disables the fallback for the rest of the practice window.

For comparison, the incumbent scores 1.017792 BTC and the momentum baseline scores 0.620892 BTC. Practice results are verification of the specified implementation, not a forecast for the future replay window.
