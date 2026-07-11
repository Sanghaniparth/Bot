import math

try:
    import MetaTrader5 as mt5
except ImportError:  # allows pure helpers/tests to run without the Windows-only package
    mt5 = None

from config import Config


def round_lot_value(volume: float, vol_min: float, vol_max: float, vol_step: float) -> float:
    """Snap volume to the nearest step, then clamp to [min, max]."""
    steps = round(volume / vol_step)
    snapped = steps * vol_step
    snapped = max(vol_min, min(vol_max, snapped))
    decimals = max(0, -int(round(math.log10(vol_step)))) if vol_step < 1 else 0
    return round(snapped, decimals)


class Mt5Client:
    def __init__(self, config: Config):
        if mt5 is None:
            raise RuntimeError(
                "MetaTrader5 package not available. Install it on Windows: pip install MetaTrader5"
            )
        self.c = config
        self._info = None

    def connect(self) -> None:
        # Pass the account details to ``initialize`` itself.  When a terminal
        # is started/attached without them it can reject the IPC connection
        # before the later ``mt5.login`` call is ever reached (error -6,
        # "Terminal: Authorization failed").
        init_args = {
            "login": self.c.mt5_login,
            "password": self.c.mt5_password,
            "server": self.c.mt5_server,
        }
        if self.c.mt5_path:
            init_args["path"] = self.c.mt5_path

        ok = mt5.initialize(**init_args)
        if not ok:
            raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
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

    def positions_view(self):
        """Bot positions as plain dicts (no MT5 types leaking to callers)."""
        out = []
        for p in self.bot_positions():
            out.append({
                "side": "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL",
                "entry": p.price_open,
                "volume": p.volume,
                "profit": p.profit,
            })
        return out

    def account_summary(self) -> dict:
        acc = mt5.account_info()
        if acc is None:
            raise RuntimeError("account_info unavailable")
        return {
            "login": acc.login,
            "server": acc.server,
            "balance": acc.balance,
            "equity": acc.equity,
            "currency": acc.currency,
            "is_demo": acc.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO,
        }

    def mid(self) -> float:
        return (self.ask() + self.bid()) / 2.0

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
