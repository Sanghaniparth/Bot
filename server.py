"""Web dashboard server for the MT5 grid bot.

Serves the dashboard and exposes JSON APIs to connect to MT5, start/stop the
bot, and poll live status. Run:  python server.py  then open http://127.0.0.1:5000
"""
import os

from flask import Flask, request, jsonify, send_file

from config import load_config
from bot_runner import BotRunner

app = Flask(__name__)
runner = BotRunner()
HERE = os.path.dirname(os.path.abspath(__file__))


@app.after_request
def add_cors(resp):
    # Allow the dashboard to talk to this backend even if it was opened from a
    # different port (e.g. VS Code Live Server on :5500) or a file:// path.
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp


def _form_env(body: dict) -> dict:
    """UI sends env-style keys; coerce all values to strings for load_config."""
    return {k: str(v) for k, v in (body or {}).items()}


@app.get("/")
def index():
    return send_file(os.path.join(HERE, "web_dashboard.html"))


@app.post("/api/connect")
def api_connect():
    try:
        cfg = load_config(_form_env(request.get_json(force=True)))
        runner.connect(cfg)
        return jsonify(ok=True, account=runner.account)
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 400


@app.post("/api/start")
def api_start():
    try:
        body = request.get_json(silent=True)
        cfg = load_config(_form_env(body)) if body else None
        runner.start(cfg)
        return jsonify(ok=True)
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 400


@app.post("/api/stop")
def api_stop():
    runner.stop()
    return jsonify(ok=True)


@app.post("/api/disconnect")
def api_disconnect():
    runner.disconnect()
    return jsonify(ok=True)


@app.get("/api/status")
def api_status():
    return jsonify(runner.snapshot())


if __name__ == "__main__":
    print("Dashboard: http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, threaded=True)
