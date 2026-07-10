# MT5 Grid + Hedge Martingale Bot — Design Spec

**Date:** 2026-07-10
**Status:** Approved for planning
**Platform:** MetaTrader 5 (Python `MetaTrader5` package), demo account first

---

## 1. Overview

A dual-side (BUY + SELL) grid martingale bot for MT5. On each cycle the bot
anchors a **base price**, opens one BUY and one SELL at the base, then adds
grid orders every `GRID_STEP` price units in each direction. Lot sizes increase
per **pair** of levels (every 2 levels) by a multiplier. When the combined
floating profit of all open positions reaches a target, the bot closes
everything, re-anchors the base at the current price, and repeats. After a
fixed number of profitable loops it stops.

**Nature of strategy:** high-risk hedged martingale/grid. Drawdown can grow
large. Demo-only enforcement and optional risk caps are built in. This is a
learning/testing tool, not financial advice.

---

## 2. Configuration (all dynamic via `.env`)

| Key | Meaning | Example |
|-----|---------|---------|
| `MT5_LOGIN` | Account number | `12345678` |
| `MT5_PASSWORD` | Account password | `secret` |
| `MT5_SERVER` | Broker server name | `Broker-Demo` |
| `MT5_PATH` | Optional path to `terminal64.exe` | *(empty)* |
| `SYMBOL` | Instrument | `XAUUSD` |
| `GRID_STEP` | **Exact price distance** between grid levels | `0.2` |
| `START_LOT` | Base lot `X` | `0.01` |
| `LOT_MULTIPLIER` | Multiplier applied per pair | `1.5` |
| `LEVELS_PER_PAIR` | How many levels share the same lot | `2` |
| `PROFIT_TARGET_USD` | Combined floating profit that closes one loop | `1.0` |
| `MAX_LOOPS` | Number of profitable loops, then stop | `6` |
| `MAX_DRAWDOWN_USD` | Emergency close+stop on floating loss (`0`=off) | `0` |
| `MAX_GRID_PAIRS` | Cap on pairs per side, no new orders beyond (`0`=off) | `0` |
| `ENFORCE_DEMO` | Refuse to run on a live account | `true` |
| `POLL_SECONDS` | Tick polling interval | `0.5` |
| `MAGIC` | Magic number to tag/identify this bot's orders | `990011` |
| `DEVIATION` | Max price slippage (points) for order fills | `20` |

`GRID_STEP` is a raw price value — "2 point" for the user's instrument means
`0.2`. The bot never interprets "point" itself; it uses the configured price
distance directly.

---

## 3. Architecture (modules)

```
bot/
├── .env.sample        # sample config, copy to .env
├── requirements.txt   # MetaTrader5, python-dotenv
├── config.py          # load + validate .env into a Config object
├── mt5_client.py      # thin MT5 wrapper (connect, price, buy, sell, close, positions, profit)
├── grid_strategy.py   # pure logic: base/level tracking, lot sizing, decisions (no MT5 import)
└── bot.py             # main loop wiring strategy + client together
```

**Isolation rationale:** `grid_strategy.py` holds only pure decision logic and
imports nothing from MT5, so it is unit-testable without a broker connection.
`mt5_client.py` holds only broker I/O. `bot.py` is the thin orchestrator.

---

## 4. Grid logic (exact rules)

### 4.1 Cycle start
- `base = current price` (mid or ask/bid per side; see 4.4).
- Immediately open **1 BUY at base (level 0)** and **1 SELL at base (level 0)**.
- Track `highest_buy_level = base`, `lowest_sell_level = base`.
- Track counts `buy_levels_placed`, `sell_levels_placed` (start at 1 after base).

### 4.2 Lot sizing (pair-wise)
For a level with index `n` (base = 0):

```
lot(n) = START_LOT * LOT_MULTIPLIER ** (n // LEVELS_PER_PAIR)
```

This reproduces the approved table:

| n | Level (base 50, step 0.2) | Lot |
|---|---------------------------|-----|
| 0 | 50.0 | X |
| 1 | 50.2 | X |
| 2 | 50.4 | X × 1.5 |
| 3 | 50.6 | X × 1.5 |
| 4 | 50.8 | X × 2.25 |
| 5 | 51.0 | X × 2.25 |

The final volume is rounded to the symbol's `volume_step` and clamped to
`[volume_min, volume_max]`.

### 4.3 Placing new orders
- **BUY:** while `current_price >= highest_buy_level + GRID_STEP`, open one BUY
  at the next level with `lot(buy_levels_placed)`, then advance
  `highest_buy_level` and increment the count. The `while` handles multi-level
  price jumps in a single tick.
- **SELL:** while `current_price <= lowest_sell_level - GRID_STEP`, open one
  SELL at the next level with `lot(sell_levels_placed)`, advance
  `lowest_sell_level` downward, increment the count.
- **Retracement:** because levels only ever extend outward (`highest_buy_level`
  up, `lowest_sell_level` down), price moving back into already-covered range
  triggers no new orders. New orders only when a new extreme level is crossed.
- If `MAX_GRID_PAIRS > 0` and that many pairs already exist on a side, no new
  order is placed on that side.

### 4.4 Price reference
- BUY orders fill at `ask`, SELL at `bid`.
- Level-crossing comparison uses the relevant side's price (ask for buy grid,
  bid for sell grid) to avoid spread-driven false triggers.

---

## 5. Profit and loop control

- Each tick: `floating = sum(p.profit for p in bot_positions)` where
  `bot_positions` are positions matching `SYMBOL` and `MAGIC`. MT5's
  `position.profit` is net of spread and swap.
- If `floating >= PROFIT_TARGET_USD`: close **all** bot positions, increment
  `loops_done`, log realized profit, re-anchor `base = current price`, reset
  level state, and start a new cycle.
- If `loops_done >= MAX_LOOPS`: close cleanly and exit.
- Cumulative realized profit is logged; expected total ≈ `MAX_LOOPS × ~$1`.

---

## 6. Risk and safety

- **Demo enforcement:** on startup, read `account_info().trade_mode`. If
  `ENFORCE_DEMO=true` and the account is not `ACCOUNT_TRADE_MODE_DEMO`, refuse
  to start.
- **Symbol check:** ensure the symbol exists and is selected/visible
  (`symbol_select`), else abort with a clear message.
- **Max drawdown (optional):** if `MAX_DRAWDOWN_USD > 0` and
  `floating <= -MAX_DRAWDOWN_USD`, emergency-close all and stop.
- **Max grid pairs (optional):** caps lot explosion per side.
- **Graceful shutdown:** on Ctrl+C, stop placing new orders; positions are left
  as-is (logged) unless a close is explicitly triggered — documented clearly.

---

## 7. Order execution details

- BUY: `TRADE_ACTION_DEAL`, `ORDER_TYPE_BUY`, price = `ask`.
- SELL: `TRADE_ACTION_DEAL`, `ORDER_TYPE_SELL`, price = `bid`.
- Close: opposite deal referencing `position` ticket, matching volume.
- `type_filling` chosen from the symbol's supported filling modes (probe
  `IOC`/`FOK`/`RETURN`); `type_time = ORDER_TIME_GTC`.
- Every `order_send` result is checked; non-`TRADE_RETCODE_DONE` is logged and
  retried a bounded number of times.

---

## 8. Testing strategy

- **Unit tests (no MT5):** `grid_strategy.py` — lot sizing table, level
  crossing (single and multi-jump), retracement no-op, pair cap, profit-target
  trigger, loop counting.
- **Integration (demo):** run against a real demo account, observe orders,
  verify close-on-target and re-anchor behavior in the MT5 terminal.

---

## 9. Out of scope

- Live-account tuning / production hardening.
- Persistence across restarts (bot assumes a fresh start each run).
- Multiple symbols simultaneously.
- Trailing stops, news filters, session filters.
