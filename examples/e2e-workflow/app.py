"""Minimal e-commerce checkout API + UI service backed directly by a real SQLite application database (orders.db)."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

CATALOG_CENTS: dict[str, int] = {
    "SKU-KB": 5000,
    "SKU-MOUSE": 2500,
    "SKU-MONITOR": 30000,
}

PROMO_DISCOUNT_BPS: dict[str, int] = {
    "VIP10": 1000,  # 10% pre-tax discount
}

TAX_RATE_BPS = 800  # 8.00% sales tax

DEMO_HTML = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Checkout Demo</title></head>
<body>
  <main>
    <h1>Checkout Service</h1>
    <p data-testid="health-badge">Orders DB backed</p>
    <form aria-label="Checkout Form">
      <label for="sku">Item SKU</label>
      <input id="sku" name="item_sku" value="SKU-KB" />
      <label for="qty">Quantity</label>
      <input id="qty" name="quantity" type="number" min="1" max="20" value="1" />
      <label for="promo">Promo Code</label>
      <input id="promo" name="promo_code" value="" />
      <button type="submit">Place Order</button>
    </form>
  </main>
</body>
</html>
"""


def _connect_db(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 10000;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


def init_db(db_path: str | Path) -> None:
    """Create schema with WAL concurrency mode and seed deterministic non-prod API users."""
    conn = _connect_db(db_path)
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                token TEXT UNIQUE NOT NULL
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                item_sku TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity >= 1 AND quantity <= 20),
                subtotal_cents INTEGER NOT NULL CHECK (subtotal_cents > 0),
                tax_cents INTEGER NOT NULL CHECK (tax_cents >= 0),
                total_cents INTEGER NOT NULL CHECK (total_cents = subtotal_cents + tax_cents),
                promo_code TEXT,
                status TEXT NOT NULL DEFAULT 'CONFIRMED',
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_orders_user_id ON orders(user_id);
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO users (id, email, token) VALUES (1, 'alice@example.com', 'alice-token-demo')"
        )
        conn.execute(
            "INSERT OR IGNORE INTO users (id, email, token) VALUES (2, 'bob@example.com', 'bob-token-demo')"
        )
        conn.commit()
    finally:
        conn.close()


def _half_up_bps(amount_cents: int, bps: int) -> int:
    raw = (Decimal(amount_cents) * Decimal(bps)) / Decimal(10000)
    return int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def calculate_pricing_cents(item_sku: str, quantity: int, promo_code: str | None = None) -> dict[str, int]:
    """Compute pre-tax discount and 8% sales tax using Decimal ROUND_HALF_UP."""
    if item_sku not in CATALOG_CENTS:
        raise ValueError(f"Unknown item_sku: {item_sku}")
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1 or quantity > 20:
        raise ValueError("quantity must be an integer between 1 and 20")

    base_cents = CATALOG_CENTS[item_sku] * quantity
    discount_cents = 0
    if promo_code:
        if promo_code not in PROMO_DISCOUNT_BPS:
            raise ValueError(f"Invalid promo_code: {promo_code}")
        discount_cents = _half_up_bps(base_cents, PROMO_DISCOUNT_BPS[promo_code])

    subtotal_cents = base_cents - discount_cents
    tax_cents = _half_up_bps(subtotal_cents, TAX_RATE_BPS)
    total_cents = subtotal_cents + tax_cents
    return {
        "subtotal_cents": subtotal_cents,
        "discount_cents": discount_cents,
        "tax_cents": tax_cents,
        "total_cents": total_cents,
    }


def make_handler(db_path: Path) -> type[BaseHTTPRequestHandler]:
    class CheckoutHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _authenticate(self) -> int | None:
            auth = self.headers.get("Authorization", "")
            if not auth.startswith("Bearer "):
                return None
            token = auth.split(" ", 1)[1].strip()
            conn = _connect_db(db_path)
            try:
                row = conn.execute("SELECT id FROM users WHERE token = ?", (token,)).fetchone()
                return int(row[0]) if row else None
            finally:
                conn.close()

        def do_GET(self) -> None:
            if self.path == "/":
                body = DEMO_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if self.path == "/health":
                self._send_json(200, {"status": "ok", "storage": "sqlite3"})
                return

            if self.path.startswith("/api/orders/"):
                actor_id = self._authenticate()
                if actor_id is None:
                    self._send_json(401, {"error": "Unauthorized"})
                    return
                try:
                    order_id = int(self.path.rsplit("/", 1)[1])
                except ValueError:
                    self._send_json(400, {"error": "Invalid order ID"})
                    return

                conn = _connect_db(db_path)
                try:
                    row = conn.execute(
                        "SELECT id, user_id, item_sku, quantity, subtotal_cents, tax_cents, total_cents, promo_code, status "
                        "FROM orders WHERE id = ?",
                        (order_id,),
                    ).fetchone()
                finally:
                    conn.close()

                if row is None:
                    self._send_json(404, {"error": "Order not found"})
                    return
                if int(row[1]) != actor_id:
                    self._send_json(403, {"error": "Forbidden: order belongs to another user"})
                    return

                self._send_json(
                    200,
                    {
                        "order_id": row[0],
                        "user_id": row[1],
                        "item_sku": row[2],
                        "quantity": row[3],
                        "subtotal_cents": row[4],
                        "tax_cents": row[5],
                        "total_cents": row[6],
                        "promo_code": row[7],
                        "status": row[8],
                    },
                )
                return

            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            if self.path != "/api/orders":
                self._send_json(404, {"error": "Not found"})
                return

            actor_id = self._authenticate()
            if actor_id is None:
                self._send_json(401, {"error": "Unauthorized"})
                return

            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8"))
                pricing = calculate_pricing_cents(
                    str(payload.get("item_sku", "")),
                    payload.get("quantity"),
                    payload.get("promo_code"),
                )
            except (json.JSONDecodeError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
                return

            now = datetime.now(UTC).isoformat()
            conn = _connect_db(db_path)
            try:
                cur = conn.execute(
                    "INSERT INTO orders (user_id, item_sku, quantity, subtotal_cents, tax_cents, total_cents, promo_code, status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'CONFIRMED', ?)",
                    (
                        actor_id,
                        payload["item_sku"],
                        payload["quantity"],
                        pricing["subtotal_cents"],
                        pricing["tax_cents"],
                        pricing["total_cents"],
                        payload.get("promo_code"),
                        now,
                    ),
                )
                conn.commit()
                order_id = int(cur.lastrowid)
            finally:
                conn.close()

            self._send_json(
                201,
                {
                    "order_id": order_id,
                    "user_id": actor_id,
                    "item_sku": payload["item_sku"],
                    "quantity": payload["quantity"],
                    **pricing,
                    "status": "CONFIRMED",
                },
            )

    return CheckoutHandler


class _CheckoutHTTPServer(ThreadingHTTPServer):
    daemon_threads = True


def start_background_server(db_path: str | Path, host: str = "127.0.0.1", port: int = 0) -> tuple[ThreadingHTTPServer, int]:
    """Start local checkout HTTP server backed directly by db_path."""
    path = Path(db_path)
    init_db(path)
    server = _CheckoutHTTPServer((host, port), make_handler(path))
    actual_port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, actual_port
