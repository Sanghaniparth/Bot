"""Headless simulator for the grid strategy.

Runs the EXACT same grid_strategy logic against a synthetic price feed, with a
fake broker that mimics the Mt5Client interface. Lets us verify base orders,
grid extension, retracement, profit-target close, and loop counting without MT5.

Profit model (per position):
    buy_profit  = (price - entry) * volume * CONTRACT
    sell_profit = (entry - price) * volume * CONTRACT
CONTRACT is the money value of a 1.0-price move per 1.0 lot (gold-like = 100,
i.e. a $1 move on 0.01 lot = $1). Adjust for other instruments.
"""
import math
import random

from grid_strategy import GridState
from bot import run_cycle_tick, should_close


class SimBroker:
    def __init__(self, contract=100.0, spread=0.02):
        self.contract = contract
        self.spread = spread
        self.price = 0.0
        self.positions = []  # list of dicts: side, entry, volume
        self.trade_log = []

    # --- price ---
    def set_price(self, price):
        self.price = price

    def ask(self):
        return self.price + self.spread / 2

    def bid(self):
        return self.price - self.spread / 2

    # --- orders (Mt5Client-compatible) ---
    def open_buy(self, lot):
        self.positions.append({"side": "BUY", "entry": self.ask(), "volume": lot})
        self.trade_log.append(("BUY", round(self.ask(), 3), round(lot, 5)))
        return len(self.positions)

    def open_sell(self, lot):
        self.positions.append({"side": "SELL", "entry": self.bid(), "volume": lot})
        self.trade_log.append(("SELL", round(self.bid(), 3), round(lot, 5)))
        return len(self.positions)

    def _pos_profit(self, p):
        if p["side"] == "BUY":
            return (self.bid() - p["entry"]) * p["volume"] * self.contract
        return (p["entry"] - self.ask()) * p["volume"] * self.contract

    def floating_profit(self):
        return sum(self._pos_profit(p) for p in self.positions)

    def close_all(self):
        realized = self.floating_profit()
        self.positions = []
        return realized


def synthetic_prices(start, n, seed=7, vol=0.08, drift=0.0):
    """Random-walk price path (deterministic via seed)."""
    rnd = random.Random(seed)
    p = start
    out = [p]
    for _ in range(n):
        p += rnd.gauss(drift, vol)
        out.append(round(p, 3))
    return out


def run_sim(cfg_kwargs, prices, profit_target, max_loops, contract=100.0, verbose=True):
    broker = SimBroker(contract=contract)
    state = GridState(**cfg_kwargs)

    loops_done = 0
    total = 0.0
    peak_positions = 0
    peak_drawdown = 0.0
    tick = 0

    broker.set_price(prices[0])
    state.start_cycle((broker.ask() + broker.bid()) / 2)
    if verbose:
        print(f"[LOOP 1] base={broker.price:.3f}")

    while tick < len(prices) and loops_done < max_loops:
        broker.set_price(prices[tick])
        run_cycle_tick(state, broker, broker.ask(), broker.bid())

        floating = broker.floating_profit()
        peak_positions = max(peak_positions, len(broker.positions))
        peak_drawdown = min(peak_drawdown, floating)

        if should_close(floating, profit_target):
            realized = broker.close_all()
            total += realized
            loops_done += 1
            if verbose:
                print(f"  [CLOSE] loop {loops_done} @price={broker.price:.3f} "
                      f"realized=${realized:.2f} total=${total:.2f} "
                      f"(had {peak_positions} pos, worst floating=${peak_drawdown:.2f})")
            if loops_done < max_loops:
                broker.set_price(prices[min(tick + 1, len(prices) - 1)])
                state.start_cycle((broker.ask() + broker.bid()) / 2)
                peak_positions = 0
                peak_drawdown = 0.0
                if verbose:
                    print(f"[LOOP {loops_done + 1}] base={broker.price:.3f}")
        tick += 1

    return {
        "loops_done": loops_done,
        "total": total,
        "ticks_used": tick,
        "leftover_positions": len(broker.positions),
    }


if __name__ == "__main__":
    cfg_kwargs = dict(grid_step=0.2, start_lot=0.01, multiplier=1.5,
                      levels_per_pair=2, max_grid_pairs=0)

    print("=== Scenario A: steady uptrend (base ~2000, gold) ===")
    prices_a = synthetic_prices(2000.0, 400, seed=1, vol=0.05, drift=0.03)
    res_a = run_sim(cfg_kwargs, prices_a, profit_target=1.0, max_loops=6, contract=100.0)
    print(f"RESULT A: {res_a}\n")

    print("=== Scenario B: choppy / oscillating (tests retracement) ===")
    prices_b = synthetic_prices(2000.0, 3000, seed=42, vol=0.12, drift=0.0)
    res_b = run_sim(cfg_kwargs, prices_b, profit_target=1.0, max_loops=6, contract=100.0)
    print(f"RESULT B: {res_b}")
