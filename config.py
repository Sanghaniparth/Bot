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

    def num(key, caster, default=None):
        raw = e.get(key, default) if default is not None else req(key)
        try:
            return caster(raw)
        except (TypeError, ValueError):
            raise ValueError(f"{key} must be a valid number (got '{raw}')")

    c = Config(
        mt5_login=num("MT5_LOGIN", int),
        mt5_password=req("MT5_PASSWORD"),
        mt5_server=req("MT5_SERVER"),
        mt5_path=e.get("MT5_PATH", ""),
        symbol=req("SYMBOL"),
        grid_step=num("GRID_STEP", float),
        start_lot=num("START_LOT", float),
        lot_multiplier=num("LOT_MULTIPLIER", float),
        levels_per_pair=num("LEVELS_PER_PAIR", int),
        profit_target_usd=num("PROFIT_TARGET_USD", float),
        max_loops=num("MAX_LOOPS", int),
        max_drawdown_usd=num("MAX_DRAWDOWN_USD", float, "0"),
        max_grid_pairs=num("MAX_GRID_PAIRS", int, "0"),
        enforce_demo=_bool(e.get("ENFORCE_DEMO", "true")),
        poll_seconds=num("POLL_SECONDS", float, "0.5"),
        magic=num("MAGIC", int, "990011"),
        deviation=num("DEVIATION", int, "20"),
    )
    _validate(c)
    return c


def _validate(c: Config) -> None:
    checks = [
        (c.grid_step > 0, "Grid step must be greater than 0"),
        (c.start_lot > 0, "Start lot must be greater than 0"),
        (c.lot_multiplier >= 1, "Multiplier must be at least 1"),
        (c.levels_per_pair >= 1, "Levels per pair must be at least 1"),
        (c.profit_target_usd > 0, "Target $ must be greater than 0"),
        (c.max_loops >= 1, "Max loops must be at least 1"),
        (c.max_drawdown_usd >= 0, "Max drawdown $ cannot be negative"),
        (c.max_grid_pairs >= 0, "Max pairs cannot be negative"),
        (c.poll_seconds > 0, "Poll seconds must be greater than 0"),
        (c.deviation >= 0, "Deviation cannot be negative"),
    ]
    bad = [msg for ok, msg in checks if not ok]
    if bad:
        raise ValueError("; ".join(bad))
