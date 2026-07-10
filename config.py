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
