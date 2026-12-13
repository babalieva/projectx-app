"""A paper-trading page for one share. Pretend money, one table in PostgreSQL."""

import logging
import os
import socket
from datetime import timezone

import psycopg
import requests
from flask import Flask, redirect, render_template_string, request, url_for

app = Flask(__name__)

# Every buy/sell is written to standard error, one line per trade.
# docker logs prints it; no file and no agent.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
)
trade_log = logging.getLogger("trades")

TICKER = os.environ["TICKER"]
FINNHUB_KEY = os.environ["FINNHUB_KEY"]
SERVER = socket.gethostname()

# The database host, from the environment file.
DB_HOST = os.environ["DB_HOST"]

STARTING_CASH = 10000.00


def connect():
    return psycopg.connect(
        host=DB_HOST,
        port=os.environ["DB_PORT"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )


def create_table():
    with connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS trades (
                id BIGSERIAL PRIMARY KEY,
                side TEXT NOT NULL,
                price NUMERIC(12, 2) NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )


def price():
    """The current share price, or 100.00 if Finnhub does not answer."""
    try:
        answer = requests.get(
            "https://finnhub.io/api/v1/quote",
            params={"symbol": TICKER, "token": FINNHUB_KEY},
            timeout=5,
        )
        return float(answer.json()["c"]) or 100.00
    except Exception:
        return 100.00


def account(conn):
    """Cash and shares, added up from every trade in the table."""
    rows = conn.execute("SELECT side, price FROM trades ORDER BY id").fetchall()
    cash = STARTING_CASH
    shares = 0
    for side, traded_price in rows:
        if side == "buy":
            cash -= float(traded_price)
            shares += 1
        else:
            cash += float(traded_price)
            shares -= 1
    return cash, shares


def recent_trades(conn):
    """The newest three trades, with equal timestamps ordered by newest ID."""
    rows = conn.execute(
        "SELECT side, price, created_at FROM trades "
        "ORDER BY created_at DESC, id DESC LIMIT 3"
    ).fetchall()
    return [
        {"side": side, "price": traded_price, "created_at": created_at.astimezone(timezone.utc)}
        for side, traded_price, created_at in rows
    ]


PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ ticker }} paper trading · release 2</title>
  <style>
    body { margin: 0; background: #f4f6f8; color: #16202a; font: 18px/1.5 system-ui, sans-serif; }
    main { max-width: 720px; margin: 60px auto; padding: 0 20px; }
    .card { background: #fff; border-radius: 16px; padding: 32px; box-shadow: 0 8px 30px #0001; }
    h1 { margin-top: 0; }
    .price { font-size: 42px; font-weight: 750; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin: 28px 0; }
    .stat { background: #eef2f6; border-radius: 10px; padding: 16px; }
    .label { color: #5d6b78; font-size: 14px; text-transform: uppercase; }
    .value { font-size: 24px; font-weight: 700; }
    .where { margin-top: 22px; color: #5d6b78; font-size: 14px; }
    button { border: 0; border-radius: 9px; padding: 12px 28px; font: inherit; font-weight: 700; cursor: pointer; }
    .buy { background: #1769e0; color: #fff; } .sell { background: #dfe5eb; color: #16202a; }
    h2 { margin-top: 32px; font-size: 24px; }
    .history { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 16px; text-align: left; }
    caption { text-align: left; color: #5d6b78; margin-bottom: 8px; }
    th, td { padding: 10px 8px; border-bottom: 1px solid #dfe5eb; white-space: nowrap; }
  </style>
</head>
<body>
<main>
  <section class="card">
    <div class="label">Paper trading, pretend money</div>
    <h1>{{ ticker }}</h1>
    <div class="price">${{ '%.2f'|format(price) }}</div>
    <div class="grid">
      <div class="stat"><div class="label">Cash</div><div class="value">${{ '%.2f'|format(cash) }}</div></div>
      <div class="stat"><div class="label">Shares</div><div class="value">{{ shares }}</div></div>
    </div>
    <form method="post" action="{{ url_for('trade') }}">
      <button class="buy" name="side" value="buy">Buy one share</button>
      <button class="sell" name="side" value="sell">Sell one share</button>
    </form>
    <h2>Recent trades</h2>
    {% if trades %}
    <div class="history">
      <table>
        <caption>Latest 3 trades, newest first</caption>
        <thead><tr><th scope="col">Side</th><th scope="col">Price</th><th scope="col">Time (UTC)</th></tr></thead>
        <tbody>
        {% for trade in trades %}
          <tr><td>{{ trade.side|capitalize }}</td><td>${{ '%.2f'|format(trade.price) }}</td><td><time datetime="{{ trade.created_at.isoformat() }}">{{ trade.created_at.strftime('%Y-%m-%d %H:%M:%S UTC') }}</time></td></tr>
        {% endfor %}
        </tbody>
      </table>
    </div>
    {% else %}
    <p>No trades yet. Buy a share to start your trade history.</p>
    {% endif %}
    <div class="where">database host: {{ db_host }}</div>
  </section>
</main>
</body>
</html>
"""


@app.get("/health")
def health():
    # This answers whether the app itself can reply. It does not ask the database
    # anything. The server name makes load balancing visible during class.
    return {"status": "ok", "server": SERVER}


@app.get("/")
def index():
    with connect() as conn:
        cash, shares = account(conn)
        trades = recent_trades(conn)
    return render_template_string(
        PAGE,
        ticker=TICKER,
        price=price(),
        cash=cash,
        shares=shares,
        db_host=DB_HOST,
        trades=trades,
    )


@app.post("/trade")
def trade():
    side = request.form.get("side")
    with connect() as conn:
        cash, shares = account(conn)
        now = price()
        allowed = (side == "buy" and cash >= now) or (side == "sell" and shares > 0)
        if allowed:
            conn.execute(
                "INSERT INTO trades (side, price) VALUES (%s, %s)", (side, now)
            )
            if side == "buy":
                cash -= now
                shares += 1
            else:
                cash += now
                shares -= 1
            trade_log.info(
                "%s 1 share of %s at $%.2f -- cash $%.2f, shares %d",
                side, TICKER, now, cash, shares,
            )
        else:
            trade_log.info(
                "rejected %s of %s at $%.2f -- cash $%.2f, shares %d",
                side, TICKER, now, cash, shares,
            )
    return redirect(url_for("index"))


create_table()
