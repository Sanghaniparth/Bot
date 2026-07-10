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
