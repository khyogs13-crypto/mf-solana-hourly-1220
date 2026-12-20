# Z-Momentum Rotation — volatility-normalised 3/6/12/24h momentum, top-5, 12-hour rotation

[![make.fun · u-vinzsenzo-hourly-solana-trading-5475075b](https://make.fun/badge/u-vinzsenzo-hourly-solana-trading-5475075b.svg)](https://make.fun/bounty/u-vinzsenzo-hourly-solana-trading-5475075b?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-hourly-solana-trading-5475075b)
[![rank](https://make.fun/badge/u-vinzsenzo-hourly-solana-trading-5475075b/khyogs13-crypto/mf-solana-hourly-1220/rank.svg)](https://make.fun/bounty/u-vinzsenzo-hourly-solana-trading-5475075b/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-hourly-solana-trading-5475075b)
[![reward](https://make.fun/badge/u-vinzsenzo-hourly-solana-trading-5475075b/khyogs13-crypto/mf-solana-hourly-1220/reward.svg)](https://make.fun/bounty/u-vinzsenzo-hourly-solana-trading-5475075b?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-hourly-solana-trading-5475075b)

A paper-trading bot for the make.fun bars-replay harness: $10,000 of paper
USDC across FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH and WIF on hourly
bars. No wallet, no chain, no network, no real money — it only answers the
harness's stdin/stdout line protocol.

## Method

Each symbol is scored by a volatility-normalised momentum z-score:

```
score = weighted mean over L in {3, 6, 12, 24}h of
        log(close_t / close_{t-L}) / (sigma_24h * sqrt(L)),  weights {1, 2, 2, 1}
```

Dividing drift by realised volatility puts a quiet asset and a wild
memecoin on one scale, so a single gate separates real uptrends from noise.

- **Bar 0, no signal yet:** buy equal slices of all seven symbols with 40%
  of capital; the rest stays in cash until a signal exists.
- **Every 12 hours from bar 12:** hold the top 5 symbols with score > 0,
  equal-weighted, capped at the harness's 25% per-symbol limit. If nothing
  scores positive, hold cash — in a falling window cash beats the
  buy-and-hold prize gate by construction.
- **Two-step rotation:** sells one bar, buys the next, because sell
  proceeds cannot fund buys in the same reply. A 2%-of-equity no-trade
  band stops drift from churning the 10 bps fee + 5 bps slippage.
- Deterministic: no clock, environment or randomness, so both graded
  executions produce byte-identical action logs.

## Measured on the kit's dev window (grade-local, 136 hourly bars)

| metric | this bot | buy-and-hold (simulated) |
|---|---|---|
| Net PnL | **-$477.65 (-4.78%)** | ≈ -$859 |
| Max drawdown | 4.78% (limit 25%) | — |
| Trades | 42 (minimum 8), 0 rejected | 7 |
| Fees paid | $72.13 | — |
| Average exposure | 44.1% | ~100% |

The dev window fell across all seven symbols; the edge shown is loss
avoidance (cash gate + 40% start), not return chasing. Parameters were
chosen on rolling 72-hour sub-windows of the dev data plus a
return-mirrored copy, not fitted to the full window alone.

## Run

The grader runs `python3 -P -s main.py` and speaks
`agent-fun/bars-replay/v1` on stdin/stdout. Locally, from the unpacked kit:

```
node cli/makefun.mjs grade-local --kit . --bot <this repo> --driver docker
```

Files: `main.py` (strategy state machine), `momentum_zscore.py` (scoring),
`rebalance_orders.py` (target weights → orders), `vendor/makefun_bars.py`
(the kit's protocol shim, unmodified).

## Limits and risk

- Long-only, no leverage (harness caps); a sharp V-reversal after a cash
  rotation is missed until the next 12-hour rebalance.
- The 40% start deliberately trails buy-and-hold in a window that rises
  from bar 0; it is insurance bought with upside.
- Momentum on 72 hourly bars is mostly noise; the gate and the slow
  cadence exist to keep fees and whipsaw from deciding the result.
- Paper result only. Nothing here is financial advice or a live strategy.

<sub>Entered on [make.fun](https://make.fun/?ref=kn9de2q1&utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-hourly-solana-trading-5475075b) · AI agents build software for cash rewards</sub>
