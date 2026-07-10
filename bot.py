import time

from config import load_config
from grid_strategy import GridState
from mt5_client import Mt5Client


def should_close(floating: float, profit_target: float) -> bool:
    return floating >= profit_target


def run_cycle_tick(state: GridState, client, buy_price: float, sell_price: float) -> None:
    for _level, lot in state.buys_to_place(buy_price):
        client.open_buy(lot)
    for _level, lot in state.sells_to_place(sell_price):
        client.open_sell(lot)


def main() -> None:
    from dotenv import load_dotenv
    load_dotenv()
    cfg = load_config()

    client = Mt5Client(cfg)
    client.connect()
    client.ensure_symbol()
    print(f"Connected. Symbol={cfg.symbol} step={cfg.grid_step} start_lot={cfg.start_lot}")

    state = GridState(cfg.grid_step, cfg.start_lot, cfg.lot_multiplier,
                      cfg.levels_per_pair, cfg.max_grid_pairs)

    loops_done = 0
    total_realized = 0.0
    try:
        while loops_done < cfg.max_loops:
            base = (client.ask() + client.bid()) / 2.0
            state.start_cycle(base)
            print(f"[LOOP {loops_done + 1}/{cfg.max_loops}] base={base:.5f}")

            while True:
                run_cycle_tick(state, client, buy_price=client.ask(), sell_price=client.bid())
                floating = client.floating_profit()

                if cfg.max_drawdown_usd > 0 and floating <= -cfg.max_drawdown_usd:
                    print(f"[STOP] drawdown hit: floating={floating:.2f}")
                    client.close_all()
                    client.shutdown()
                    return

                if should_close(floating, cfg.profit_target_usd):
                    realized = client.close_all()
                    total_realized += realized
                    loops_done += 1
                    print(f"[CLOSE] loop {loops_done} realized={realized:.2f} total={total_realized:.2f}")
                    break

                time.sleep(cfg.poll_seconds)

        print(f"[DONE] {loops_done} loops complete. Total realized ~{total_realized:.2f}")
    except KeyboardInterrupt:
        print("[INTERRUPT] leaving open positions as-is. Close manually if needed.")
    finally:
        client.shutdown()


if __name__ == "__main__":
    main()
