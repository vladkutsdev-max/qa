"""Live API contract, auth boundary, negative validation, and SQL persistence checks for Restful-Booker."""

from __future__ import annotations

import os
import sqlite3
import sys
import unittest
import uuid
from pathlib import Path
from typing import Any

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

from client import RestfulBookerClient, init_booking_db, upsert_booking_row

BASE_URL = os.environ.get("BOOKER_BASE_URL", "https://restful-booker.herokuapp.com")


def _sample_booking(lastname_suffix: str, price: int = 180) -> dict[str, Any]:
    return {
        "firstname": "Vlad",
        "lastname": f"QA-{lastname_suffix}",
        "totalprice": price,
        "depositpaid": True,
        "bookingdates": {
            "checkin": "2026-06-01",
            "checkout": "2026-06-05",
        },
        "additionalneeds": "Late Checkout",
    }


def _assert_booking_contract(case: unittest.TestCase, payload: dict[str, Any]) -> None:
    expected_keys = {"firstname", "lastname", "totalprice", "depositpaid", "bookingdates"}
    case.assertTrue(expected_keys.issubset(payload.keys()), f"Missing contract keys: {payload}")
    case.assertIsInstance(payload["firstname"], str)
    case.assertIsInstance(payload["lastname"], str)
    case.assertIsInstance(payload["totalprice"], int)
    case.assertIsInstance(payload["depositpaid"], bool)
    dates = payload["bookingdates"]
    case.assertIsInstance(dates, dict)
    case.assertIn("checkin", dates)
    case.assertIn("checkout", dates)
    case.assertGreater(dates["checkout"], dates["checkin"])


class TestRestfulBookerApiAndSql(unittest.TestCase):
    client: RestfulBookerClient
    token: str

    @classmethod
    def setUpClass(cls) -> None:
        cls.client = RestfulBookerClient(BASE_URL)
        cls.token = cls.client.create_token()

    def setUp(self) -> None:
        self._created_ids: list[int] = []

    def tearDown(self) -> None:
        for booking_id in self._created_ids:
            self.client.request(
                "DELETE",
                f"/booking/{booking_id}",
                headers={"Cookie": f"token={self.token}"},
            )

    def _create_managed_booking(self, price: int = 180) -> tuple[int, dict[str, Any]]:
        suffix = uuid.uuid4().hex[:8]
        req_body = _sample_booking(suffix, price=price)
        resp = self.client.request("POST", "/booking", req_body)
        self.assertEqual(resp.status, 200, resp.raw_text)
        self.assertIsInstance(resp.body, dict)
        booking_id = int(resp.body["bookingid"])
        self._created_ids.append(booking_id)
        return booking_id, req_body

    def test_01_health_ping_returns_201(self) -> None:
        resp = self.client.request("GET", "/ping")
        self.assertEqual(resp.status, 201)

    def test_02_auth_rejects_bad_credentials_and_issues_token_on_valid_login(self) -> None:
        good = self.client.request("POST", "/auth", {"username": "admin", "password": "password123"})
        self.assertEqual(good.status, 200)
        self.assertIsInstance(good.body, dict)
        self.assertTrue(good.body.get("token"))

        bad = self.client.request("POST", "/auth", {"username": "admin", "password": "wrong-password"})
        self.assertEqual(bad.status, 200)
        self.assertIsInstance(bad.body, dict)
        self.assertNotIn("token", bad.body)
        self.assertEqual(bad.body.get("reason"), "Bad credentials")

    def test_03_create_and_fetch_booking_enforces_schema_contract(self) -> None:
        booking_id, expected = self._create_managed_booking(price=210)
        fetched = self.client.request("GET", f"/booking/{booking_id}")
        self.assertEqual(fetched.status, 200)
        self.assertIsInstance(fetched.body, dict)
        _assert_booking_contract(self, fetched.body)
        self.assertEqual(fetched.body["firstname"], expected["firstname"])
        self.assertEqual(fetched.body["lastname"], expected["lastname"])
        self.assertEqual(fetched.body["totalprice"], 210)

    def test_04_put_requires_auth_and_replaces_entire_booking(self) -> None:
        booking_id, _ = self._create_managed_booking(price=150)
        updated_body = {
            "firstname": "Ada",
            "lastname": "Lovelace",
            "totalprice": 320,
            "depositpaid": False,
            "bookingdates": {"checkin": "2026-07-10", "checkout": "2026-07-14"},
            "additionalneeds": "Airport Transfer",
        }

        unauth = self.client.request("PUT", f"/booking/{booking_id}", updated_body)
        self.assertEqual(unauth.status, 403)

        authed = self.client.request(
            "PUT",
            f"/booking/{booking_id}",
            updated_body,
            headers={"Cookie": f"token={self.token}"},
        )
        self.assertEqual(authed.status, 200)
        _assert_booking_contract(self, authed.body)
        self.assertEqual(authed.body, updated_body)

    def test_05_patch_updates_price_without_clobbering_existing_fields(self) -> None:
        booking_id, expected = self._create_managed_booking(price=180)
        patched = self.client.request(
            "PATCH",
            f"/booking/{booking_id}",
            {"totalprice": 245},
            headers={"Cookie": f"token={self.token}"},
        )
        self.assertEqual(patched.status, 200)
        _assert_booking_contract(self, patched.body)
        self.assertEqual(patched.body["totalprice"], 245)
        self.assertEqual(patched.body["firstname"], expected["firstname"])
        self.assertEqual(patched.body["lastname"], expected["lastname"])

    def test_06_delete_requires_auth_and_returns_404_after_removal(self) -> None:
        booking_id, _ = self._create_managed_booking(price=99)

        unauth_del = self.client.request("DELETE", f"/booking/{booking_id}")
        self.assertEqual(unauth_del.status, 403)

        auth_del = self.client.request(
            "DELETE",
            f"/booking/{booking_id}",
            headers={"Cookie": f"token={self.token}"},
        )
        self.assertEqual(auth_del.status, 201)

        after_get = self.client.request("GET", f"/booking/{booking_id}")
        self.assertEqual(after_get.status, 404)

    def test_07_filter_bookings_by_name_returns_created_booking_id(self) -> None:
        booking_id, expected = self._create_managed_booking(price=125)
        listed = self.client.request(
            "GET",
            "/booking",
            query={"firstname": expected["firstname"], "lastname": expected["lastname"]},
        )
        self.assertEqual(listed.status, 200)
        self.assertIsInstance(listed.body, list)
        ids = {int(row["bookingid"]) for row in listed.body}
        self.assertIn(booking_id, ids)

    def test_08_negative_incomplete_payload_returns_non_2xx_and_missing_id_returns_404(self) -> None:
        # Public Restful-Booker returns HTTP 500 on malformed/incomplete POST payloads
        # (documented server gap instead of HTTP 400); verify it is never silently accepted.
        bad_post = self.client.request("POST", "/booking", {"firstname": "IncompleteOnly"})
        self.assertGreaterEqual(bad_post.status, 400)

        missing = self.client.request("GET", "/booking/999999999")
        self.assertEqual(missing.status, 404)

    def test_09_sql_ledger_reconciles_api_create_patch_and_delete_state(self) -> None:
        with sqlite3.connect(":memory:") as conn:
            init_booking_db(conn)

            # 1. API CREATE -> sync SQL -> verify persisted row matches API GET
            booking_id, _ = self._create_managed_booking(price=180)
            created_api = self.client.request("GET", f"/booking/{booking_id}")
            self.assertEqual(created_api.status, 200)
            upsert_booking_row(conn, booking_id, created_api.body, status="ACTIVE")

            row = conn.execute(
                "SELECT firstname, lastname, totalprice, status, checkin, checkout FROM bookings WHERE booking_id = ?",
                (booking_id,),
            ).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row[2], 180)
            self.assertEqual(row[3], "ACTIVE")
            self.assertEqual(row[0], created_api.body["firstname"])

            # 2. API PATCH -> update SQL -> assert total revenue sum & preserved columns
            patched = self.client.request(
                "PATCH",
                f"/booking/{booking_id}",
                {"totalprice": 265},
                headers={"Cookie": f"token={self.token}"},
            )
            self.assertEqual(patched.status, 200)
            upsert_booking_row(conn, booking_id, patched.body, status="ACTIVE")

            totals = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(totalprice), 0) FROM bookings WHERE status = 'ACTIVE'"
            ).fetchone()
            self.assertEqual(totals, (1, 265))

            # 3. API DELETE -> verify 404 upstream and tombstone transition in SQL
            deleted = self.client.request(
                "DELETE",
                f"/booking/{booking_id}",
                headers={"Cookie": f"token={self.token}"},
            )
            self.assertEqual(deleted.status, 201)
            self.assertEqual(self.client.request("GET", f"/booking/{booking_id}").status, 404)
            conn.execute("UPDATE bookings SET status = 'DELETED' WHERE booking_id = ?", (booking_id,))
            conn.commit()

            active_after_delete = conn.execute(
                "SELECT COUNT(*) FROM bookings WHERE status = 'ACTIVE'"
            ).fetchone()[0]
            self.assertEqual(active_after_delete, 0)

    def test_10_sql_schema_constraints_block_negative_price_and_inverted_dates(self) -> None:
        with sqlite3.connect(":memory:") as conn:
            init_booking_db(conn)
            bad_dates = {
                "firstname": "Test",
                "lastname": "Boundary",
                "totalprice": 100,
                "depositpaid": True,
                "bookingdates": {"checkin": "2026-08-10", "checkout": "2026-08-05"},
                "additionalneeds": "",
            }
            with self.assertRaises(sqlite3.IntegrityError):
                upsert_booking_row(conn, 1001, bad_dates, status="ACTIVE")

            bad_price = {
                "firstname": "Test",
                "lastname": "Boundary",
                "totalprice": -1,
                "depositpaid": True,
                "bookingdates": {"checkin": "2026-08-01", "checkout": "2026-08-05"},
                "additionalneeds": "",
            }
            with self.assertRaises(sqlite3.IntegrityError):
                upsert_booking_row(conn, 1002, bad_price, status="ACTIVE")


if __name__ == "__main__":
    unittest.main()
