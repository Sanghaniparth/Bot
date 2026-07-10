"""Threaded runner that drives the grid strategy against a live MT5 connection
and exposes a thread-safe snapshot for the web dashboard to poll."""
import threading
import time
from collections import deque

from grid_strategy import GridState
from bot import run_cycle_tick, should_close


class BotRunner:
    def __init__(self):
        self._lock = threading.RLock()
        self._thread = None
        self.client = None
        self.cfg = None
        self.running = False
        self.connected = False
        self.account = {}
        self._reset_run()

    # ---------- state ----------
    def _reset_run(self):
        self.price = 0.0
        self.base = 0.0
        self.grid_step = 0.0
        self.buy_placed = 0
        self.sell_placed = 0
        self.floating = 0.0
        self.loops_done = 0
        self.max_loops = 0
        self.total = 0.0
        self.worst = 0.0
        self.positions = []
        self.loop_log = []
        self.price_hist = deque(maxlen=320)
        self.events = deque(maxlen=80)
        self.status = "idle"
        self.error = ""

    def log(self, msg):
        self.events.appendleft(msg)

    # ---------- lifecycle ----------
    def connect(self, cfg):
        from mt5_client import Mt5Client  # imported lazily (Windows-only package)
        self.cfg = cfg
        self.client = Mt5Client(cfg)
        self.client.connect()
        self.client.ensure_symbol()
        self.account = self.client.account_summary()
        self.connected = True
        kind = "DEMO" if self.account["is_demo"] else "LIVE"
        self.log(f"Connected {self.account['login']} @ {self.account['server']} [{kind}] "
                 f"balance={self.account['balance']:.2f} {self.account['currency']}")

    def start(self, cfg=None):
        if not self.connected:
            raise RuntimeError("Connect to MT5 first")
        if self.running:
            return
        if cfg is not None:
            self.cfg = cfg  # allow param edits without reconnecting
        with self._lock:
            self._reset_run()
            self.grid_step = self.cfg.grid_step
            self.max_loops = self.cfg.max_loops
            self.status = "running"
        self.running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False

    def disconnect(self):
        self.stop()
        if self.client is not None:
            try:
                self.client.shutdown()
            except Exception:
                pass
        self.connected = False

    # ---------- main loop ----------
    def _run(self):
        c = self.cfg
        client = self.client
        gs = GridState(c.grid_step, c.start_lot, c.lot_multiplier,
                       c.levels_per_pair, c.max_grid_pairs)
        try:
            base = client.mid()
            gs.start_cycle(base)
            with self._lock:
                self.base = base
            self.log(f"Loop 1 - base {base:.5f}")

            while self.running and self.loops_done < c.max_loops:
                before_b, before_s = gs.buy_levels_placed, gs.sell_levels_placed
                run_cycle_tick(gs, client, client.ask(), client.bid())
                if gs.buy_levels_placed > before_b:
                    self.log(f"BUY  x{gs.buy_levels_placed - before_b} placed")
                if gs.sell_levels_placed > before_s:
                    self.log(f"SELL x{gs.sell_levels_placed - before_s} placed")

                floating = client.floating_profit()
                with self._lock:
                    self.price = client.mid()
                    self.base = gs.base
                    self.buy_placed = gs.buy_levels_placed
                    self.sell_placed = gs.sell_levels_placed
                    self.floating = floating
                    self.positions = client.positions_view()
                    self.price_hist.append(round(self.price, 3))
                    if floating < self.worst:
                        self.worst = floating

                if c.max_drawdown_usd > 0 and floating <= -c.max_drawdown_usd:
                    self.log(f"STOP drawdown hit floating={floating:.2f}")
                    client.close_all()
                    with self._lock:
                        self.status = "stopped (drawdown)"
                    break

                if should_close(floating, c.profit_target_usd):
                    positions = client.positions_view()
                    gp = sum(p["profit"] for p in positions if p["profit"] >= 0)
                    gl = sum(p["profit"] for p in positions if p["profit"] < 0)
                    npos = len(positions)
                    winners = sum(1 for p in positions if p["profit"] >= 0)
                    realized = client.close_all()
                    with self._lock:
                        self.total += realized
                        self.loops_done += 1
                        self.loop_log.append({
                            "loop": self.loops_done, "net": realized,
                            "gp": gp, "gl": gl, "worst": self.worst,
                            "pos": npos, "winners": winners,
                        })
                        self.positions = []
                    self.log(f"CLOSE loop {self.loops_done} net {realized:.2f} "
                             f"profit {gp:.2f} loss {gl:.2f} worst {self.worst:.2f}")
                    if self.loops_done >= c.max_loops:
                        with self._lock:
                            self.status = "done"
                        break
                    base = client.mid()
                    gs.start_cycle(base)
                    with self._lock:
                        self.base = base
                        self.worst = 0.0
                    self.log(f"Loop {self.loops_done + 1} - base {base:.5f}")

                time.sleep(c.poll_seconds)
        except Exception as e:
            with self._lock:
                self.error = str(e)
                self.status = "error"
            self.log(f"ERROR {e}")
        finally:
            self.running = False
            with self._lock:
                if self.status == "running":
                    self.status = "stopped"

    # ---------- snapshot ----------
    def snapshot(self):
        with self._lock:
            return {
                "connected": self.connected,
                "running": self.running,
                "status": self.status,
                "error": self.error,
                "account": self.account,
                "price": self.price,
                "base": self.base,
                "grid_step": self.grid_step,
                "buy_placed": self.buy_placed,
                "sell_placed": self.sell_placed,
                "floating": self.floating,
                "loops_done": self.loops_done,
                "max_loops": self.max_loops,
                "total": self.total,
                "worst": self.worst,
                "positions": list(self.positions),
                "loop_log": list(self.loop_log),
                "events": list(self.events),
                "price_hist": list(self.price_hist),
            }
