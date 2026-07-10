"""Pure grid/martingale decision logic. No MT5 imports."""

EPS = 1e-9


def lot_for_level(start_lot: float, multiplier: float, levels_per_pair: int, n: int) -> float:
    """Lot for grid level index n (base = 0). Lot increases every pair."""
    return start_lot * (multiplier ** (n // levels_per_pair))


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
