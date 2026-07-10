from mt5_client import round_lot_value


def test_round_lot_snaps_to_step():
    assert round_lot_value(0.0225, 0.01, 100.0, 0.01) == 0.02
    v = round_lot_value(0.015, 0.01, 100.0, 0.01)
    assert v in (0.01, 0.02)


def test_round_lot_clamps_min_max():
    assert round_lot_value(0.001, 0.01, 100.0, 0.01) == 0.01
    assert round_lot_value(500.0, 0.01, 100.0, 0.01) == 100.0
