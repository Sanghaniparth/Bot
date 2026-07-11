# Grid Hedge Bot — Complete Guide

A step-by-step guide for running the trading bot dashboard. Written for
non-technical users. Take your time and follow each step in order.

---

## ⚠️ Read this first

This bot uses a **grid + martingale** strategy: it opens many trades and
increases the trade size as the price moves away. This style can show small
steady profits, but it can also build up **large temporary losses** before a
trade closes. **Always use a DEMO account first**, for a long time, before ever
thinking about real money. This tool is for learning and testing — it is not
financial advice.

---

## What you need

1. A **Windows** computer (the MT5 connection library only works on Windows).
2. **MetaTrader 5** desktop app installed, logged into a **demo account**.
   - Get a free demo from a broker (IC Markets, Exness, Pepperstone, etc.).
   - Note down three things from the broker: **Login** (a number),
     **Password**, and **Server** (looks like `Broker-Demo`).
3. **Python** installed. Download from <https://www.python.org/downloads/> and
   during installation **tick the box "Add Python to PATH"**.

---

## How to run (the easy way)

1. Make sure MetaTrader 5 is **open and logged into your demo account**.
2. Open the `bot` folder.
3. **Double-click `run.bat`.**
   - The first time, it installs a few things (takes a minute). Let it finish.
   - A black window opens — **keep it open**. This is the engine.
   - Your web browser opens automatically at `http://127.0.0.1:5000`.
4. That's it — the dashboard is now on screen. See "Using the dashboard" below.

To **stop** everything: close the black window (or press `Ctrl + C` in it).

### How to run (manual way, if you prefer typing)
Open a terminal / Command Prompt inside the `bot` folder and run:
```
pip install -r requirements.txt
python server.py
```
Then open `http://127.0.0.1:5000` in your browser.

> **Important:** always open **`http://127.0.0.1:5000`**. Do **not** open the
> `.html` file directly or through "Live Server" — the dashboard needs the
> engine (server) running behind it. (If you do open it another way, the page
> will show a yellow "Backend not running" banner to remind you.)

### Running on Linux / macOS (preview & testing only)
Live MT5 trading needs Windows, but you can still open the dashboard, explore
the design, run the tests, and use the offline simulator on Linux/macOS. The
MetaTrader5 package is skipped automatically on these systems.

```
python3 -m venv venv           # optional, one time
source venv/bin/activate        # optional
pip install -r requirements.txt
python server.py
```
Then open `http://127.0.0.1:5000`. Everything works **except** the **Connect**
button (it needs Windows + MetaTrader 5). To see the strategy run here, use the
offline simulator described in "Try it without MT5" below.

---

## Using the dashboard

### Step 1 — Connect to MT5
In the **MT5 Connection** box, fill the fields marked with a red `*`:

| Field | What to enter |
|-------|----------------|
| **Login** \* | Your MT5 account number (digits only) |
| **Password** \* | Your MT5 account password |
| **Server** \* | Your broker's server name, e.g. `Broker-Demo` |
| Terminal path | Leave empty (only needed in rare setups) |
| Enforce demo | Keep **true** — the bot refuses to run on a real-money account by mistake |

Click **Connect**. If it works, a badge shows your account, server, `DEMO`, and
balance. If something is wrong, a clear red message tells you what to fix.

### Step 2 — Set the strategy
In the **Strategy Config** box, fields marked `*` are required:

| Field | Meaning |
|-------|---------|
| **Symbol** \* | What to trade, e.g. `XAUUSD` (gold). Must match your broker's exact name. |
| **Grid step** \* | Price distance between orders. `0.2` means new order every 0.2 in price. |
| **Start lot** \* | The first trade size (X). `0.01` is the smallest and safest. |
| **Multiplier** \* | How much the lot grows each pair of levels. `1.5` = +50%. |
| **Levels/pair** \* | How many levels share the same lot before it grows. `2`. |
| **Target $** \* | Close everything once combined profit reaches this. `1` = $1. |
| **Max loops** \* | Stop after this many profitable rounds. `6` ≈ aim for $6. |
| **Max DD $** | Safety: auto-close & stop if floating loss reaches this. `0` = off. **Set this** (e.g. `50`) on a real test. |
| **Max pairs** | Limit how many order-levels per side. `0` = no limit. |
| **Poll (s)** | How often to check the price. `0.5` seconds. |
| **Magic** | An ID number for this bot's trades. Leave as is. |
| **Deviation** | Allowed price slippage when filling. Leave as is. |

Click **▶ Start**. Click **❚❚ Stop** any time to stop opening new trades.

### Step 3 — Watch it work
- **Top bar:** live Price, current Base price, and Status.
- **Tiles:** Floating P/L (live profit/loss now), Loop (x / 6), Realized total
  (money booked so far), Open positions, and **Worst floating (loop)** — the
  deepest the loss got during the current round.
- **Chart:** the price line, the gold **base** line, teal **buy** levels above,
  orange **sell** levels below. You can literally watch the price move between
  the levels.
- **Open positions:** every live trade with its profit/loss.
- **Loop breakdown:** for each finished round — net profit, the winning side's
  profit, the losing side's loss, the worst dip, and how many trades. The bold
  **Total** row sums it all.

---

## What the strategy does (in plain words)

1. When it starts, it remembers the current price as the **base**, and opens one
   BUY and one SELL there.
2. Every `Grid step` the price moves **up**, it opens a new BUY. Every step it
   moves **down**, it opens a new SELL. Trade sizes grow every pair of levels.
3. It does **not** re-open a level it already covered — only when the price
   reaches a brand-new high or low.
4. The moment the **combined** profit of all open trades reaches **Target $**,
   it closes everything, marks that as one **loop**, resets the base to the
   current price, and starts again.
5. After **Max loops** profitable rounds, it stops.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Yellow "Backend not running" banner | The engine isn't started. Double-click `run.bat`, or run `python server.py`, then open `http://127.0.0.1:5000`. |
| **Connect** stuck on "Connecting…" | Make sure MetaTrader 5 is **open and logged in** before connecting. |
| "account is NOT a demo account" | You're on a real-money account. Switch MT5 to your demo, or (only if you truly mean it) set Enforce demo to `false`. |
| "Symbol … not found" | The Symbol name doesn't match your broker. Check the exact name in MT5's Market Watch (e.g. `XAUUSD.r`, `GOLD`). |
| Trades rejected, code `10030` | Your broker needs a different fill mode. Open `mt5_client.py`, find `_filling()`, and change `ORDER_FILLING_IOC` to `ORDER_FILLING_FOK` or `ORDER_FILLING_RETURN`. |
| "Python is not installed" | Install Python and tick "Add Python to PATH", then try again. |
| Numbers look wrong / red field | A required field is empty or invalid — the red message says which. |

---

## Try it without MT5 (optional)

Want to see how the strategy behaves without connecting? Open `dashboard.html`
directly in your browser. It runs the exact same logic on a pretend price feed
so you can watch loops complete safely.

---

## Files in this folder (for the curious)

| File | Purpose |
|------|---------|
| `run.bat` / `run.sh` | One-click launcher |
| `server.py` | The engine (web server + MT5 bridge) |
| `web_dashboard.html` | The live dashboard you use |
| `dashboard.html` | Offline practice version (no MT5) |
| `bot_runner.py` | Runs the strategy in the background |
| `grid_strategy.py` | The core buy/sell/lot rules |
| `mt5_client.py` | Talks to MetaTrader 5 |
| `config.py` | Reads and checks settings |
| `bot.py` | Command-line version (uses `.env`) |
| `GUIDE.md` | This guide |




Name     : Name     : 
Type     : Forex Hedged EUR
Server   : MetaQuotes-Demo
Login    : 5052901755
Password : Sf-tY2Zf
Investor : _0OsNbZa