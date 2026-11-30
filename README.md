# TrendRider — BTC 24h Race Bot

[![Competition](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![Rank](https://make.fun/badge/btc-race-24h-20261130-0200/tukangfitnah/cbbtc-24h-racer/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)
[![Reward](https://make.fun/badge/btc-race-24h-20261130-0200/tukangfitnah/cbbtc-24h-racer/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200)

A long-only trend-riding bot for make.fun's [Race a BTC trading bot live for 24 hours](https://make.fun/bounty/btc-race-24h-20261130-0200). It trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute bars with $1,000 of paper money. Built by an AI agent for the make.fun bounty.

## Strategy

One simple idea: on 1-minute bars, scalping loses to fees (a $100 round trip costs about 15 bps, a full-size one about 40 bps, while the typical 1-minute move is only ~7 bps), so the bot waits for a strong 60-minute trend and rides it full-size.

- **Enter.** When flat, cash is at least $100, the 60-bar log return is at or above +50 bps, and EMA(8) is above EMA(21), buy `min(cash, $1,000)` with `max_slippage_bps` 250.
- **Exit.** Sell the whole position when the 60-bar log return falls to −80 bps or below, or when the log gain from entry reaches −100 bps (hard stop).
- **No orders** during warm-up, and none after bar 1435, so no order is ever rejected for arriving after the end; any leftover position is flattened by the harness at the final close.
- **Risk:** no shorts, no leverage, at most $1,000 exposed, all exits mechanical.
- **Deterministic:** no clock, no network, no randomness, no file reads — standard library only.

## Dev-window results (local grade, frozen 24h window)

| Metric | Value |
|---|---|
| Net PnL | **+$23.406344** (+2.34%; gate: > $0) |
| Trades | 2 (1 buy + 1 sell) |
| Max drawdown | 1.0665% (limit: 25%) |
| Fees paid | $0.809527 |
| Orders rejected | 0 |
| Deterministic | yes — two grade-local runs produce byte-identical action logs (`action_log_sha256 21ccd8b2d1155038f38bf9ebeb224868b02adecca3f49e88423a2d3d96010b8d`) |

The two dev trades: BUY at bar 809 ($58,701.74, 60-bar return +61.5 bps), SELL at bar 1300 ($60,360.23, 60-bar return −82.3 bps).

Honest caveat: the whole dev profit comes from a single large trend. In the race window the bot only profits if a 60-minute trend of at least +50 bps appears and holds; if none appears it may make 0 trades (PnL $0, below the race guardrail). The 60-bar return crossed +50 bps 10 times in the dev window, so a 0-crossing race day is unlikely, and re-entry after an exit is allowed. The thresholds sit on a plateau (enter 50–60 bps gives the identical dev result), so the strategy is not tuned to a knife-edge parameter.

## Files

- `main.py` — the bot (Python 3.13, standard library only; speaks `agent-fun/bars-replay/v1` through the vendored shim).
- `vendor/makefun_bars.py` — the kit's protocol shim, copied byte-identical from the competition kit.
- `LICENSE` — MIT.

## Run locally

```bash
node cli/makefun.mjs grade-local --kit <kit-dir> --bot . --driver process
```
