from grid_strategy import lot_for_level, GridState


def test_lot_pairwise_table():
    f = lambda n: round(lot_for_level(0.01, 1.5, 2, n), 6)
    assert f(0) == 0.01      # pair 0
    assert f(1) == 0.01      # pair 0
    assert f(2) == 0.015     # pair 1  (0.01 * 1.5)
    assert f(3) == 0.015     # pair 1
    assert f(4) == 0.0225    # pair 2  (0.01 * 1.5^2)
    assert f(5) == 0.0225    # pair 2
    assert f(6) == 0.03375   # pair 3


def make_state(max_pairs=0):
    return GridState(grid_step=0.2, start_lot=0.01, multiplier=1.5,
                     levels_per_pair=2, max_grid_pairs=max_pairs)


def test_base_order_placed_once():
    s = make_state(); s.start_cycle(50.0)
    buys = s.buys_to_place(50.0)
    assert buys == [(50.0, 0.01)]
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
    assert [round(l, 6) for l, _ in got] == [50.2, 50.4, 50.6]
    assert s.buys_to_place(70.0) == []
