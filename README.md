# MT5 Grid + Hedge Bot (demo-first)

Dual-side grid martingale bot for MetaTrader 5. Opens BUY + SELL grids around a
base price, scales lots per pair, and closes everything once combined floating
profit hits a target — repeating for a fixed number of loops.

## Platform note
The `MetaTrader5` package runs on **Windows only** (needs the MT5 desktop
terminal). Pure logic + unit tests run anywhere; live trading needs Windows.

## Setup (Windows)
1. Install MetaTrader 5 desktop and log into a **demo** account.
2. `pip install -r requirements.txt`
3. `copy .env.sample .env` and fill in your demo credentials + tunables.

## Run — two ways

### A) Web dashboard (recommended — enter everything in the browser)
```
python server.py
```
Open **http://127.0.0.1:5000**. Fill the MT5 connection + strategy config right
in the page, click **Connect**, then **Start**. Watch live price/grid levels,
floating P/L, per-loop profit-vs-loss breakdown, positions, and the event log.
No `.env` needed — all fields are entered in the UI.

### B) Headless CLI (uses .env)
```
python bot.py
```
Reads config from `.env` and runs without a UI.

## Config (.env)
- `GRID_STEP` — raw price distance between grid levels (e.g. `0.2` means levels
  50.0, 50.2, 50.4, ...). The code never interprets "points" — it uses this price value directly.
- `START_LOT`, `LOT_MULTIPLIER`, `LEVELS_PER_PAIR` — lot scales every pair:
  `lot(n) = START_LOT * MULTIPLIER^(n // LEVELS_PER_PAIR)`.
  With defaults: 0.01, 0.01, 0.015, 0.015, 0.0225, 0.0225, ...
- `PROFIT_TARGET_USD` — combined floating profit that closes a loop.
- `MAX_LOOPS` — stop after this many profitable loops (e.g. 6 = target ~$6).
- `MAX_DRAWDOWN_USD`, `MAX_GRID_PAIRS` — optional safety (0 = off).
- `ENFORCE_DEMO=true` — refuses to run on a live account.
- `POLL_SECONDS`, `MAGIC`, `DEVIATION` — runtime knobs.

## Offline visual (no MT5, no server)
Open `dashboard.html` directly in a browser to explore the strategy on a
synthetic price feed — same logic, no connection needed.

## Tests
```
python -m pytest -v
```
(`test_mt5_client` only covers the pure lot-rounding helper, so the suite runs
without the MetaTrader5 package installed.)

## Grid rules
- Cycle start: base = current price; open 1 BUY + 1 SELL at base.
- New BUY only when price crosses a NEW high above the highest placed level;
  new SELL only on a NEW low. Retracement into covered range does nothing.
- On combined floating profit >= target: close all, re-anchor base, repeat.

## Troubleshooting
- **Order rejected, retcode 10030 (unsupported filling mode):** change
  `_filling()` in `mt5_client.py` from `ORDER_FILLING_IOC` to
  `ORDER_FILLING_FOK` or `ORDER_FILLING_RETURN` (broker-dependent).

## Warning
This is a martingale/grid strategy. Drawdown can grow very large. Test on demo
only, for a long time, before ever considering real money.
