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
