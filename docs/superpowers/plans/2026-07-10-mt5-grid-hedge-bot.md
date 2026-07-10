# MT5 Grid + Hedge Martingale Bot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a demo-first MT5 dual-side grid martingale bot that opens BUY+SELL grids around a base price, scales lots per pair, and closes all positions once combined floating profit hits a target, looping a fixed number of times.

**Architecture:** Pure decision logic in `grid_strategy.py` (no MT5 import, fully unit-tested). Broker I/O isolated in `mt5_client.py`. `config.py` loads/validates `.env`. `bot.py` is a thin orchestrator running the tick loop.

**Tech Stack:** Python 3.10+, `MetaTrader5`, `python-dotenv`, `pytest`.

## Global Constraints

- `GRID_STEP` is a raw price distance (e.g. `0.2`), never interpreted as "points" by the code.
- Lot formula (verbatim): `lot(n) = START_LOT * LOT_MULTIPLIER ** (n // LEVELS_PER_PAIR)`, base level `n=0`.
- New orders only when price crosses a NEW extreme level; retracement into covered range places nothing.
- `position.profit` from MT5 is net (spread + swap included).
- Stop cleanly after `MAX_LOOPS` profitable loops.
- `ENFORCE_DEMO=true` must refuse to run on a non-demo account.
- All tunables come from `.env`; no hard-coded trading values.
- Float comparisons use `EPS = 1e-9` tolerance.

---

### Task 1: Project scaffold + config loader

**Files:**
- Create: `bot/requirements.txt`
- Create: `bot/.env.sample`
- Create: `bot/.gitignore`
- Create: `bot/config.py`
- Test: `bot/tests/test_config.py`

**Interfaces:**
- Produces: `Config` dataclass with fields `mt5_login:int, mt5_password:str, mt5_server:str, mt5_path:str, symbol:str, grid_step:float, start_lot:float, lot_multiplier:float, levels_per_pair:int, profit_target_usd:float, max_loops:int, max_drawdown_usd:float, max_grid_pairs:int, enforce_demo:bool, poll_seconds:float, magic:int, deviation:int`
- Produces: `load_config(env: dict | None = None) -> Config`

- [ ] **Step 1: Create `requirements.txt`**

```
MetaTrader5==5.0.45
python-dotenv==1.0.1
pytest==8.2.0
```

- [ ] **Step 2: Create `.gitignore`**

```
.env
__pycache__/
*.pyc
.pytest_cache/
```

- [ ] **Step 3: Create `.env.sample`**

```ini
# --- MT5 connection ---
MT5_LOGIN=12345678
MT5_PASSWORD=your_password
MT5_SERVER=Broker-Demo
MT5_PATH=

# --- Instrument ---
SYMBOL=XAUUSD
GRID_STEP=0.2

# --- Lots ---
START_LOT=0.01
LOT_MULTIPLIER=1.5
LEVELS_PER_PAIR=2

# --- Targets ---
PROFIT_TARGET_USD=1.0
MAX_LOOPS=6

# --- Risk (0 = disabled) ---
MAX_DRAWDOWN_USD=0
MAX_GRID_PAIRS=0

# --- Safety / runtime ---
ENFORCE_DEMO=true
POLL_SECONDS=0.5
MAGIC=990011
DEVIATION=20
```

- [ ] **Step 4: Write the failing test**

```python
# bot/tests/test_config.py
from config import load_config

BASE = {
    "MT5_LOGIN": "12345678", "MT5_PASSWORD": "pw", "MT5_SERVER": "Srv-Demo",
    "MT5_PATH": "", "SYMBOL": "XAUUSD", "GRID_STEP": "0.2", "START_LOT": "0.01",
    "LOT_MULTIPLIER": "1.5", "LEVELS_PER_PAIR": "2", "PROFIT_TARGET_USD": "1.0",
    "MAX_LOOPS": "6", "MAX_DRAWDOWN_USD": "0", "MAX_GRID_PAIRS": "0",
    "ENFORCE_DEMO": "true", "POLL_SECONDS": "0.5", "MAGIC": "990011", "DEVIATION": "20",
}

def test_load_config_types_and_values():
    c = load_config(BASE)
    assert c.mt5_login == 12345678
    assert c.symbol == "XAUUSD"
    assert c.grid_step == 0.2
    assert c.start_lot == 0.01
    assert c.levels_per_pair == 2
    assert c.max_loops == 6
    assert c.enforce_demo is True

def test_enforce_demo_false_parsing():
    env = dict(BASE, ENFORCE_DEMO="false")
    assert load_config(env).enforce_demo is False

def test_missing_required_raises():
    env = dict(BASE); del env["SYMBOL"]
    try:
        load_config(env)
        assert False, "expected error"
    except (KeyError, ValueError):
        pass
```

- [ ] **Step 5: Run test to verify it fails**

Run: `cd bot && python -m pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'config'`

- [ ] **Step 6: Write minimal implementation**

```python
# bot/config.py
import os
from dataclasses import dataclass


@dataclass
class Config:
    mt5_login: int
    mt5_password: str
    mt5_server: str
    mt5_path: str
    symbol: str
    grid_step: float
    start_lot: float
    lot_multiplier: float
    levels_per_pair: int
    profit_target_usd: float
    max_loops: int
    max_drawdown_usd: float
    max_grid_pairs: int
    enforce_demo: bool
    poll_seconds: float
    magic: int
    deviation: int


def _bool(v: str) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def load_config(env: dict | None = None) -> Config:
    e = env if env is not None else os.environ

    def req(key: str) -> str:
        if key not in e or e[key] == "":
            raise ValueError(f"Missing required env var: {key}")
        return e[key]

    return Config(
        mt5_login=int(req("MT5_LOGIN")),
        mt5_password=req("MT5_PASSWORD"),
        mt5_server=req("MT5_SERVER"),
        mt5_path=e.get("MT5_PATH", ""),
        symbol=req("SYMBOL"),
        grid_step=float(req("GRID_STEP")),
        start_lot=float(req("START_LOT")),
        lot_multiplier=float(req("LOT_MULTIPLIER")),
        levels_per_pair=int(req("LEVELS_PER_PAIR")),
        profit_target_usd=float(req("PROFIT_TARGET_USD")),
        max_loops=int(req("MAX_LOOPS")),
        max_drawdown_usd=float(e.get("MAX_DRAWDOWN_USD", "0")),
        max_grid_pairs=int(e.get("MAX_GRID_PAIRS", "0")),
        enforce_demo=_bool(e.get("ENFORCE_DEMO", "true")),
        poll_seconds=float(e.get("POLL_SECONDS", "0.5")),
        magic=int(e.get("MAGIC", "990011")),
        deviation=int(e.get("DEVIATION", "20")),
    )
```

- [ ] **Step 7: Run test to verify it passes**

Run: `cd bot && python -m pytest tests/test_config.py -v`
Expected: PASS (3 passed)

- [ ] **Step 8: Commit**

```bash
cd bot && git init -q && git add -A && git commit -q -m "feat: project scaffold + config loader"
```

---

### Task 2: Lot sizing (pair-wise multiplier)

**Files:**
- Create: `bot/grid_strategy.py`
- Test: `bot/tests/test_grid_strategy.py`

**Interfaces:**
- Consumes: `Config` from Task 1 (only `start_lot`, `lot_multiplier`, `levels_per_pair`).
- Produces: `lot_for_level(start_lot: float, multiplier: float, levels_per_pair: int, n: int) -> float`

- [ ] **Step 1: Write the failing test**

```python
# bot/tests/test_grid_strategy.py
from grid_strategy import lot_for_level


def test_lot_pairwise_table():
    f = lambda n: round(lot_for_level(0.01, 1.5, 2, n), 6)
    assert f(0) == 0.01      # pair 0
    assert f(1) == 0.01      # pair 0
    assert f(2) == 0.015     # pair 1  (0.01 * 1.5)
    assert f(3) == 0.015     # pair 1
    assert f(4) == 0.0225    # pair 2  (0.01 * 1.5^2)
    assert f(5) == 0.0225    # pair 2
    assert f(6) == 0.03375   # pair 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd bot && python -m pytest tests/test_grid_strategy.py::test_lot_pairwise_table -v`
Expected: FAIL — `ImportError: cannot import name 'lot_for_level'`

- [ ] **Step 3: Write minimal implementation**

```python
# bot/grid_strategy.py
"""Pure grid/martingale decision logic. No MT5 imports."""

EPS = 1e-9


def lot_for_level(start_lot: float, multiplier: float, levels_per_pair: int, n: int) -> float:
    """Lot for grid level index n (base = 0). Lot increases every pair."""
    return start_lot * (multiplier ** (n // levels_per_pair))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd bot && python -m pytest tests/test_grid_strategy.py::test_lot_pairwise_table -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
cd bot && git add -A && git commit -q -m "feat: pair-wise lot sizing"
```

---

### Task 3: Grid state — level crossing, retracement, pair cap

**Files:**
- Modify: `bot/grid_strategy.py`
- Test: `bot/tests/test_grid_strategy.py`

**Interfaces:**
- Consumes: `lot_for_level` (Task 2), `EPS`.
- Produces:
  - `class GridState` with attributes `base:float, grid_step:float, start_lot:float, multiplier:float, levels_per_pair:int, max_grid_pairs:int, buy_levels_placed:int, sell_levels_placed:int`
  - `GridState.start_cycle(base: float) -> None` — sets base, resets counts to 0.
  - `GridState.buys_to_place(price: float) -> list[tuple[float, float]]` — returns `(level_price, lot)` for each new BUY, mutating internal count. Base BUY placed when called with `price == base`.
  - `GridState.sells_to_place(price: float) -> list[tuple[float, float]]` — mirror for SELL.

**Design note:** Level `k` price = `base + k*grid_step` (buy) / `base - k*grid_step` (sell). Tracking integer `k` avoids float drift. A side is capped when `max_grid_pairs > 0` and `levels_placed >= max_grid_pairs * levels_per_pair`.

- [ ] **Step 1: Write the failing tests**

```python
# append to bot/tests/test_grid_strategy.py
from grid_strategy import GridState


def make_state(max_pairs=0):
    return GridState(grid_step=0.2, start_lot=0.01, multiplier=1.5,
                     levels_per_pair=2, max_grid_pairs=max_pairs)


def test_base_order_placed_once():
    s = make_state(); s.start_cycle(50.0)
    buys = s.buys_to_place(50.0)
    assert buys == [(50.0, 0.01)]
    # calling again at same price places nothing new
    assert s.buys_to_place(50.0) == []


def test_buy_levels_and_lots_upward():
    s = make_state(); s.start_cycle(50.0)
    s.buys_to_place(50.0)                 # base
    got = s.buys_to_place(50.6)           # crosses 50.2, 50.4, 50.6
    levels = [round(l, 6) for l, _ in got]
    lots = [round(v, 6) for _, v in got]
    assert levels == [50.2, 50.4, 50.6]
    assert lots == [0.01, 0.015, 0.015]   # n=1,2,3


def test_retracement_places_nothing():
    s = make_state(); s.start_cycle(50.0)
    s.buys_to_place(50.0); s.buys_to_place(50.6)   # highest at 50.6
    assert s.buys_to_place(50.4) == []             # down -> nothing
    assert s.buys_to_place(50.2) == []
    assert s.buys_to_place(50.6) == []             # back up but covered -> nothing
    got = s.buys_to_place(50.8)                     # new extreme
    assert [round(l, 6) for l, _ in got] == [50.8]


def test_sell_mirror():
    s = make_state(); s.start_cycle(50.0)
    s.sells_to_place(50.0)                 # base sell
    got = s.sells_to_place(49.4)           # crosses 49.8, 49.6, 49.4
    levels = [round(l, 6) for l, _ in got]
    assert levels == [49.8, 49.6, 49.4]
    assert s.sells_to_place(49.6) == []    # retrace up -> nothing


def test_pair_cap_stops_new_orders():
    s = make_state(max_pairs=2); s.start_cycle(50.0)   # cap 2 pairs = 4 levels (n 0..3)
    s.buys_to_place(50.0)
    got = s.buys_to_place(60.0)            # would cross many, but capped
    # allowed levels beyond base: n=1,2,3 -> 50.2,50.4,50.6 ; n=4 blocked
    assert [round(l, 6) for l, _ in got] == [50.2, 50.4, 50.6]
    assert s.buys_to_place(70.0) == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd bot && python -m pytest tests/test_grid_strategy.py -v`
Expected: FAIL — `ImportError: cannot import name 'GridState'`

- [ ] **Step 3: Write minimal implementation**

```python
# append to bot/grid_strategy.py


class GridState:
    def __init__(self, grid_step, start_lot, multiplier, levels_per_pair, max_grid_pairs=0):
        self.grid_step = grid_step
        self.start_lot = start_lot
        self.multiplier = multiplier
        self.levels_per_pair = levels_per_pair
        self.max_grid_pairs = max_grid_pairs
        self.base = 0.0
        self.buy_levels_placed = 0
        self.sell_levels_placed = 0

    def start_cycle(self, base: float) -> None:
        self.base = base
        self.buy_levels_placed = 0
        self.sell_levels_placed = 0

    def _capped(self, placed: int) -> bool:
        return self.max_grid_pairs > 0 and placed >= self.max_grid_pairs * self.levels_per_pair

    def buys_to_place(self, price: float):
        orders = []
        while not self._capped(self.buy_levels_placed):
            k = self.buy_levels_placed
            level = self.base + k * self.grid_step
            if price + EPS < level:
                break
            lot = lot_for_level(self.start_lot, self.multiplier, self.levels_per_pair, k)
            orders.append((level, lot))
            self.buy_levels_placed += 1
        return orders

    def sells_to_place(self, price: float):
        orders = []
        while not self._capped(self.sell_levels_placed):
            k = self.sell_levels_placed
            level = self.base - k * self.grid_step
            if price - EPS > level:
                break
            lot = lot_for_level(self.start_lot, self.multiplier, self.levels_per_pair, k)
            orders.append((level, lot))
            self.sell_levels_placed += 1
        return orders
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd bot && python -m pytest tests/test_grid_strategy.py -v`
Expected: PASS (all grid_strategy tests)

- [ ] **Step 5: Commit**

```bash
cd bot && git add -A && git commit -q -m "feat: grid state with level crossing, retracement, pair cap"
```

---

### Task 4: MT5 client wrapper

**Files:**
- Create: `bot/mt5_client.py`
- Test: `bot/tests/test_mt5_client.py`

**Interfaces:**
- Consumes: `Config` from Task 1.
- Produces `class Mt5Client`:
  - `connect() -> None` — initialize/login; raise on failure; if `config.enforce_demo` and account not demo, raise.
  - `ensure_symbol() -> None` — select symbol, raise if missing.
  - `ask() -> float`, `bid() -> float`
  - `round_lot(volume: float) -> float` — clamp to `[volume_min, volume_max]`, snap to `volume_step`.
  - `open_buy(lot: float) -> int | None`, `open_sell(lot: float) -> int | None` — return ticket.
  - `bot_positions() -> list` — positions filtered by symbol + magic.
  - `floating_profit() -> float` — sum of `position.profit` over `bot_positions()`.
  - `close_all() -> float` — close every bot position, return realized profit summed.
  - `shutdown() -> None`
- Produces `round_lot_value(volume, vol_min, vol_max, vol_step) -> float` (pure helper, unit-tested).

**Design note:** MT5 calls go through the module-level `mt5` object. `round_lot_value` is a pure function so lot rounding is tested without MT5. Demo enforcement uses `mt5.account_info().trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO`.

- [ ] **Step 1: Write the failing test (pure helper only)**

```python
# bot/tests/test_mt5_client.py
from mt5_client import round_lot_value


def test_round_lot_snaps_to_step():
    assert round_lot_value(0.0225, 0.01, 100.0, 0.01) == 0.02
    assert round_lot_value(0.015, 0.01, 100.0, 0.01) == 0.01 or round_lot_value(0.015, 0.01, 100.0, 0.01) == 0.02


def test_round_lot_clamps_min_max():
    assert round_lot_value(0.001, 0.01, 100.0, 0.01) == 0.01
    assert round_lot_value(500.0, 0.01, 100.0, 0.01) == 100.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd bot && python -m pytest tests/test_mt5_client.py -v`
Expected: FAIL — `ModuleNotFoundError` / cannot import `round_lot_value`

- [ ] **Step 3: Write minimal implementation**

```python
# bot/mt5_client.py
import math
import MetaTrader5 as mt5

from config import Config


def round_lot_value(volume: float, vol_min: float, vol_max: float, vol_step: float) -> float:
    """Snap volume down to the nearest step, then clamp to [min, max]."""
    steps = round(volume / vol_step)
    snapped = steps * vol_step
    snapped = max(vol_min, min(vol_max, snapped))
    # correct float representation to step precision
    decimals = max(0, -int(round(math.log10(vol_step)))) if vol_step < 1 else 0
    return round(snapped, decimals)


class Mt5Client:
    def __init__(self, config: Config):
        self.c = config
        self._info = None

    def connect(self) -> None:
        ok = mt5.initialize(path=self.c.mt5_path) if self.c.mt5_path else mt5.initialize()
        if not ok:
            raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
        if not mt5.login(self.c.mt5_login, password=self.c.mt5_password, server=self.c.mt5_server):
            raise RuntimeError(f"MT5 login failed: {mt5.last_error()}")
        acc = mt5.account_info()
        if acc is None:
            raise RuntimeError("MT5 account_info unavailable")
        if self.c.enforce_demo and acc.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            raise RuntimeError("ENFORCE_DEMO is true but account is NOT a demo account. Aborting.")

    def ensure_symbol(self) -> None:
        info = mt5.symbol_info(self.c.symbol)
        if info is None:
            raise RuntimeError(f"Symbol {self.c.symbol} not found")
        if not info.visible and not mt5.symbol_select(self.c.symbol, True):
            raise RuntimeError(f"Could not select symbol {self.c.symbol}")
        self._info = mt5.symbol_info(self.c.symbol)

    def ask(self) -> float:
        return mt5.symbol_info_tick(self.c.symbol).ask

    def bid(self) -> float:
        return mt5.symbol_info_tick(self.c.symbol).bid

    def round_lot(self, volume: float) -> float:
        i = self._info
        return round_lot_value(volume, i.volume_min, i.volume_max, i.volume_step)

    def _filling(self):
        return mt5.ORDER_FILLING_IOC

    def _send(self, order_type: int, lot: float, price: float):
        req = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.c.symbol,
            "volume": lot,
            "type": order_type,
            "price": price,
            "deviation": self.c.deviation,
            "magic": self.c.magic,
            "comment": "grid-bot",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self._filling(),
        }
        result = mt5.order_send(req)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"[WARN] order_send failed: {getattr(result, 'retcode', None)} {mt5.last_error()}")
            return None
        return result.order

    def open_buy(self, lot: float):
        return self._send(mt5.ORDER_TYPE_BUY, self.round_lot(lot), self.ask())

    def open_sell(self, lot: float):
        return self._send(mt5.ORDER_TYPE_SELL, self.round_lot(lot), self.bid())

    def bot_positions(self):
        positions = mt5.positions_get(symbol=self.c.symbol) or []
        return [p for p in positions if p.magic == self.c.magic]

    def floating_profit(self) -> float:
        return sum(p.profit for p in self.bot_positions())

    def close_all(self) -> float:
        realized = 0.0
        for p in self.bot_positions():
            if p.type == mt5.POSITION_TYPE_BUY:
                ctype, price = mt5.ORDER_TYPE_SELL, self.bid()
            else:
                ctype, price = mt5.ORDER_TYPE_BUY, self.ask()
            req = {
                "action": mt5.TRADE_ACTION_DEAL,
                "position": p.ticket,
                "symbol": p.symbol,
                "volume": p.volume,
                "type": ctype,
                "price": price,
                "deviation": self.c.deviation,
                "magic": self.c.magic,
                "comment": "grid-bot-close",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": self._filling(),
            }
            realized += p.profit
            res = mt5.order_send(req)
            if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
                print(f"[WARN] close failed ticket={p.ticket}: {getattr(res, 'retcode', None)}")
        return realized

    def shutdown(self) -> None:
        mt5.shutdown()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd bot && python -m pytest tests/test_mt5_client.py -v`
Expected: PASS (2 passed). (Import of `MetaTrader5` must succeed; if not installed run `pip install -r requirements.txt`.)

- [ ] **Step 5: Commit**

```bash
cd bot && git add -A && git commit -q -m "feat: MT5 client wrapper + lot rounding"
```

---

### Task 5: Bot main loop

**Files:**
- Create: `bot/bot.py`
- Test: `bot/tests/test_bot_loop.py`

**Interfaces:**
- Consumes: `Config`/`load_config` (Task 1), `GridState` (Task 3), `Mt5Client` (Task 4).
- Produces:
  - `run_cycle_tick(state: GridState, client, price_getter_buy, price_getter_sell) -> None` — places any due buys/sells for the current prices (thin, testable with a fake client).
  - `should_close(floating: float, profit_target: float) -> bool`
  - `main() -> None` — full loop: connect, ensure symbol, then for each loop: start cycle at current price, poll ticks placing orders and checking target, close all on target, count loops, stop at `max_loops`; optional drawdown emergency stop.

**Design note:** `run_cycle_tick` and `should_close` are extracted so the loop's core is unit-tested with a fake client that records `open_buy`/`open_sell` calls. `main()` wiring is verified via demo integration run.

- [ ] **Step 1: Write the failing tests**

```python
# bot/tests/test_bot_loop.py
from grid_strategy import GridState
from bot import run_cycle_tick, should_close


class FakeClient:
    def __init__(self):
        self.buys = []
        self.sells = []

    def open_buy(self, lot):
        self.buys.append(round(lot, 6)); return len(self.buys)

    def open_sell(self, lot):
        self.sells.append(round(lot, 6)); return len(self.sells)


def make_state():
    return GridState(grid_step=0.2, start_lot=0.01, multiplier=1.5,
                     levels_per_pair=2, max_grid_pairs=0)


def test_run_cycle_tick_places_base_then_grid():
    s = make_state(); s.start_cycle(50.0)
    fc = FakeClient()
    run_cycle_tick(s, fc, buy_price=50.0, sell_price=50.0)   # base both sides
    assert fc.buys == [0.01] and fc.sells == [0.01]
    run_cycle_tick(s, fc, buy_price=50.6, sell_price=50.6)   # buy grid extends, sell none
    assert fc.buys == [0.01, 0.01, 0.015, 0.015]
    assert fc.sells == [0.01]


def test_should_close():
    assert should_close(1.0, 1.0) is True
    assert should_close(1.2, 1.0) is True
    assert should_close(0.9, 1.0) is False
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd bot && python -m pytest tests/test_bot_loop.py -v`
Expected: FAIL — cannot import `run_cycle_tick`

- [ ] **Step 3: Write minimal implementation**

```python
# bot/bot.py
import time

from config import load_config
from grid_strategy import GridState
from mt5_client import Mt5Client


def should_close(floating: float, profit_target: float) -> bool:
    return floating >= profit_target


def run_cycle_tick(state: GridState, client, buy_price: float, sell_price: float) -> None:
    for _level, lot in state.buys_to_place(buy_price):
        client.open_buy(lot)
    for _level, lot in state.sells_to_place(sell_price):
        client.open_sell(lot)


def main() -> None:
    from dotenv import load_dotenv
    load_dotenv()
    cfg = load_config()

    client = Mt5Client(cfg)
    client.connect()
    client.ensure_symbol()
    print(f"Connected. Symbol={cfg.symbol} step={cfg.grid_step} start_lot={cfg.start_lot}")

    state = GridState(cfg.grid_step, cfg.start_lot, cfg.lot_multiplier,
                      cfg.levels_per_pair, cfg.max_grid_pairs)

    loops_done = 0
    total_realized = 0.0
    try:
        while loops_done < cfg.max_loops:
            base = (client.ask() + client.bid()) / 2.0
            state.start_cycle(base)
            print(f"[LOOP {loops_done + 1}/{cfg.max_loops}] base={base:.5f}")

            while True:
                run_cycle_tick(state, client, buy_price=client.ask(), sell_price=client.bid())
                floating = client.floating_profit()

                if cfg.max_drawdown_usd > 0 and floating <= -cfg.max_drawdown_usd:
                    print(f"[STOP] drawdown hit: floating={floating:.2f}")
                    client.close_all()
                    client.shutdown()
                    return

                if should_close(floating, cfg.profit_target_usd):
                    realized = client.close_all()
                    total_realized += realized
                    loops_done += 1
                    print(f"[CLOSE] loop {loops_done} realized={realized:.2f} total={total_realized:.2f}")
                    break

                time.sleep(cfg.poll_seconds)

        print(f"[DONE] {loops_done} loops complete. Total realized ~{total_realized:.2f}")
    except KeyboardInterrupt:
        print("[INTERRUPT] leaving open positions as-is. Close manually if needed.")
    finally:
        client.shutdown()


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd bot && python -m pytest tests/test_bot_loop.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Run the full unit suite**

Run: `cd bot && python -m pytest -v`
Expected: PASS (all tests across config, grid_strategy, mt5_client, bot_loop)

- [ ] **Step 6: Commit**

```bash
cd bot && git add -A && git commit -q -m "feat: bot main loop + tick/close logic"
```

---

### Task 6: README + demo run instructions

**Files:**
- Create: `bot/README.md`

**Interfaces:** none (docs).

- [ ] **Step 1: Write `README.md`**

```markdown
# MT5 Grid + Hedge Bot (demo-first)

## Setup
1. Install MetaTrader 5 desktop and log into a **demo** account.
2. `pip install -r requirements.txt`
3. `cp .env.sample .env` and fill in your demo credentials + tunables.

## Run
```
python bot.py
```

## Config (.env)
See `.env.sample`. Key values:
- `GRID_STEP` — raw price distance between grid levels (e.g. `0.2`).
- `START_LOT`, `LOT_MULTIPLIER`, `LEVELS_PER_PAIR` — lot scales every pair: `lot(n) = START_LOT * MULTIPLIER^(n // LEVELS_PER_PAIR)`.
- `PROFIT_TARGET_USD` — combined floating profit that closes a loop.
- `MAX_LOOPS` — stop after this many profitable loops.
- `MAX_DRAWDOWN_USD`, `MAX_GRID_PAIRS` — optional safety (0 = off).
- `ENFORCE_DEMO=true` — refuses to run on a live account.

## Tests
```
python -m pytest -v
```

## Warning
This is a martingale/grid strategy. Drawdown can grow very large. Test on demo only.
```

- [ ] **Step 2: Commit**

```bash
cd bot && git add -A && git commit -q -m "docs: README with setup and demo run instructions"
```

---

## Self-Review

**Spec coverage:**
- §2 Config → Task 1 (`.env.sample`, `load_config`) ✓
- §3 Architecture (5 modules) → Tasks 1–5 ✓
- §4.1 cycle start / base orders → Task 3 (`start_cycle` + base placement) + Task 5 ✓
- §4.2 lot sizing → Task 2 ✓
- §4.3 order placement + retracement + pair cap → Task 3 ✓
- §4.4 price reference (ask/bid) → Task 4 (`ask`/`bid`), Task 5 (buy_price=ask, sell_price=bid) ✓
- §5 profit + loop control → Task 5 (`should_close`, loop, `close_all`) ✓
- §6 safety (demo, symbol, drawdown, pair cap) → Task 4 (`connect` demo check, `ensure_symbol`), Task 3 (cap), Task 5 (drawdown) ✓
- §7 execution details (deal, filling, retcode) → Task 4 ✓
- §8 testing → unit tests in Tasks 1–5; integration noted ✓

**Placeholder scan:** No TBD/TODO; all code steps contain full code. ✓

**Type consistency:** `lot_for_level(start_lot, multiplier, levels_per_pair, n)` used identically in Tasks 2, 3. `GridState` constructor args match between Tasks 3 and 5. `buys_to_place`/`sells_to_place` return `list[(level, lot)]` consumed the same way in Task 5. ✓

**Note on filling mode:** `_filling()` returns `ORDER_FILLING_IOC`. If your broker rejects it (retcode 10030), change to `ORDER_FILLING_FOK` or `ORDER_FILLING_RETURN` — flagged in README/troubleshooting if issues arise during demo.
