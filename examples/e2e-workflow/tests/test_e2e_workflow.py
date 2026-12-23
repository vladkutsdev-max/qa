"""Deterministic HTTP API + UI HTML + direct SQLite (orders.db) integration tests for checkout PR workflow."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

E2E_DIR = Path(__file__).resolve().parents[1]
if str(E2E_DIR) not in sys.path:
    sys.path.insert(0, str(E2E_DIR))

from app import start_background_server


def _http_json(
    url: str,
    *,
    method: str = "GET",
    payload: dict | None = None,
    token: str | None = None,
) -> tuple[int, dict]:
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


class TestE2ECheckoutWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "orders.db"
        self.server, port = start_background_server(self.db_path)
        self.base_url = f"http://127.0.0.1:{port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self._tmp.cleanup()

    def test_req001_ui_shell_and_unauthenticated_api_401(self) -> None:
        with urllib.request.urlopen(f"{self.base_url}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("Place Order", html)
            self.assertIn('data-testid="health-badge"', html)

        status, body = _http_json(
            f"{self.base_url}/api/orders",
            method="POST",
            payload={"item_sku": "SKU-KB", "quantity": 1},
        )
        self.assertEqual(status, 401)
        self.assertEqual(body["error"], "Unauthorized")

    def test_req002_quantity_and_promo_boundary_rejections_leave_orders_db_empty(self) -> None:
        invalid_payloads = [
            {"item_sku": "SKU-KB", "quantity": 0},
            {"item_sku": "SKU-KB", "quantity": 21},
            {"item_sku": "SKU-UNKNOWN", "quantity": 1},
            {"item_sku": "SKU-KB", "quantity": 1, "promo_code": "INVALID99"},
        ]
        for payload in invalid_payloads:
            status, _ = _http_json(
                f"{self.base_url}/api/orders",
                method="POST",
                payload=payload,
                token="alice-token-demo",
            )
            self.assertEqual(status, 400, f"Expected 400 for {payload}")

        conn = sqlite3.connect(str(self.db_path))
        try:
            count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            self.assertEqual(count, 0)
        finally:
            conn.close()

    def test_req003_vip10_discount_half_up_tax_persists_directly_in_orders_db(self) -> None:
        # SKU-KB (5000 cents) -> 10% VIP10 off = 4500 cents -> 8% tax = 360 cents -> total = 4860 cents
        status, created = _http_json(
            f"{self.base_url}/api/orders",
            method="POST",
            payload={"item_sku": "SKU-KB", "quantity": 1, "promo_code": "VIP10"},
            token="alice-token-demo",
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["subtotal_cents"], 4500)
        self.assertEqual(created["tax_cents"], 360)
        self.assertEqual(created["total_cents"], 4860)

        # Direct application DB query (real orders.db storage, NOT a shadow ledger)
        conn = sqlite3.connect(str(self.db_path))
        try:
            row = conn.execute(
                "SELECT user_id, item_sku, quantity, subtotal_cents, tax_cents, total_cents, promo_code, status "
                "FROM orders WHERE id = ?",
                (created["order_id"],),
            ).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row, (1, "SKU-KB", 1, 4500, 360, 4860, "VIP10", "CONFIRMED"))
        finally:
            conn.close()

    def test_req004_cross_tenant_idor_read_denied_with_403(self) -> None:
        status_create, created = _http_json(
            f"{self.base_url}/api/orders",
            method="POST",
            payload={"item_sku": "SKU-MOUSE", "quantity": 2},
            token="alice-token-demo",
        )
        self.assertEqual(status_create, 201)
        order_id = created["order_id"]

        # Bob attempting to read Alice's order MUST receive 403 Forbidden
        status_idor, body_idor = _http_json(
            f"{self.base_url}/api/orders/{order_id}",
            method="GET",
            token="bob-token-demo",
        )
        self.assertEqual(status_idor, 403)
        self.assertIn("Forbidden", body_idor["error"])

        # Missing ID returns 404
        status_missing, _ = _http_json(
            f"{self.base_url}/api/orders/99999",
            method="GET",
            token="bob-token-demo",
        )
        self.assertEqual(status_missing, 404)


if __name__ == "__main__":
    unittest.main()
