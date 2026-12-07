# STRATEGY.md — BTC Ledger bot v4 "Delayed Core + Trend-Filtered Leg"

## Idea in one paragraph

The dev window (1–4 Dec 2026, 288 fifteen-minute steps) opens flat and then
rallies about 9% in its second half, on all three assets. Buying the core at
step 0 pays the opening price for no reason; waiting a little buys it cheaper
and costs nothing when the open is flat. The leg is a single RAY dip-buy that
rides the rally, with a trend filter so it never buys a dip inside a falling
trend. Everything else — sizing, exits, the guard — is there to keep the
worst drawdown shallow, because the score is final BTC times (1 − worst
drawdown).

## Rules

**Core — 67% of holdings into ETH, bought once.**
- Buy when ETH's close dips 100bp below its 24-step rolling maximum, or at
  step 48 at the latest, whichever comes first. On the dev window the dip
  fires at step 42 (fill step 43 at 27,896 pBTC per ETH, vs 27,964 at step 0).
- A 300bp guard below the core's peak since entry sells the whole core. A
  guard-sold core is never re-bought: re-buying after a guard exit whipsaws
  the core down in a falling market (verified on the bear-flipped window).
- The delay is capped at step 48, so in a window that rallies from step 0
  the core still catches most of the move (verified on the second-half-only
  window: 1.0858e12 vs v3's 1.0840e12).

**Leg — RAY only, 33% of holdings, afford-capped.**
- Buy when RAY's close dips 300bp below its 48-step rolling maximum AND
  RAY's 96-step return is above −500bp. The trend filter refuses dip-buys
  into a falling trend; it does not change the dev trades, but it lifts the
  bear-flipped score from 0.8168 to 0.8240 of the dev score.
- Exit at +1200bp take-profit or a 1000bp trailing stop from the peak since
  entry, whichever comes first. On dev the leg buys at step 91, sells at
  step 251 (+13%), buys again at step 256 and rides to the close.
- Sizing is afford-capped: a buy never spends more BTC than the balance
  holds, counting buys still waiting to fill, so no order is ever rejected
  for insufficient BTC.

**What was tried and rejected (dev window, same replay):** high-frequency
mean-reversion legs (bounce entries, max-hold exits, cooldowns — all worse);
pyramid adds (no effect); partial take-profits (worse); stop-losses on the
leg (worse — this market mean-reverts, so a stop locks in a loss before the
bounce); core splits across assets (worse); champion rotation between assets
(1.0025e12, far worse); vol-scaled dip thresholds (no gain); range-position
filters on the entry candle (no gain).

## Why this beats v3

v3 bought its ETH core at step 0 and its RAY leg on a 300bp dip with no
trend filter: dev 1.087.576.225.483, bear-flipped 0.8124, shuffled mean
0.9341, first half 0.9908e12, second half 1.0840e12. v4 keeps the same leg
shape but buys the core on the dip and filters the leg by trend:
**dev 1.089.378.837.791 (+1.802.612.308, +0.166%), final 1.108.744.797.322,
worst drawdown 17.466 ppm, 4 trades** — and is more robust on every
synthetic window: bear-flipped 0.8240, shuffled (30 seeds) mean 0.9401,
first half 0.9935e12, second half 1.0858e12.

## Implementation notes

- Pure Python standard library; exact integer arithmetic (pBTC), no floats
  in any money path.
- Orders fill at the open of the asset's next candle, so a pending order is
  settled when that asset's next line arrives, at that line's open. Total
  holdings E (BTC balance + positions at latest closes) is tracked exactly,
  so every spend is computed from true E.
- One decision per input line, answered before the next line is read. A line
  the bot cannot parse is answered with a hold. Nothing is written to disk.
  Deterministic: the same input always gives the same decisions.
