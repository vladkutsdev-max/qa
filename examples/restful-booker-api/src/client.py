"""Thin typed client and SQLite shadow ledger for Restful-Booker API + DB integrity verification."""

from __future__ import annotations

import json
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ApiResponse:
    status: int
    headers: dict[str, str]
    body: Any
    raw_text: str


class RestfulBookerClient:
    """Zero-dependency HTTP client for https://restful-booker.herokuapp.com."""

    def __init__(self, base_url: str = "https://restful-booker.herokuapp.com", timeout: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ) -> ApiResponse:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"

        req_headers = {"Accept": "application/json", "User-Agent": "qa-engineering-toolkit/1.0"}
        if headers:
            req_headers.update(headers)

        data: bytes | None = None
        if payload is not None:
            req_headers.setdefault("Content-Type", "application/json")
            data = json.dumps(payload).encode("utf-8")

        req = urllib.request.Request(url, data=data, headers=req_headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return ApiResponse(resp.status, dict(resp.headers.items()), _parse_json_safe(raw), raw)
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            return ApiResponse(exc.code, dict(exc.headers.items()), _parse_json_safe(raw), raw)

    def create_token(self, username: str = "admin", password: str = "password123") -> str:
        resp = self.request("POST", "/auth", {"username": username, "password": password})
        if resp.status != 200 or not isinstance(resp.body, dict) or "token" not in resp.body:
            raise RuntimeError(f"Failed to authenticate against /auth: status={resp.status} body={resp.raw_text}")
        return str(resp.body["token"])


def _parse_json_safe(raw: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def init_booking_db(conn: sqlite3.Connection) -> None:
    """Initialize relational schema with integrity checks for booking persistence checks."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS bookings (
            booking_id INTEGER PRIMARY KEY,
            firstname TEXT NOT NULL,
            lastname TEXT NOT NULL,
            totalprice INTEGER NOT NULL CHECK (totalprice >= 0),
            depositpaid INTEGER NOT NULL CHECK (depositpaid IN (0, 1)),
            checkin TEXT NOT NULL,
            checkout TEXT NOT NULL,
            additionalneeds TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'DELETED')),
            CHECK (checkout > checkin)
        );
        """
    )


def upsert_booking_row(conn: sqlite3.Connection, booking_id: int, booking: dict[str, Any], status: str = "ACTIVE") -> None:
    dates = booking["bookingdates"]
    conn.execute(
        """
        INSERT INTO bookings (
            booking_id, firstname, lastname, totalprice, depositpaid, checkin, checkout, additionalneeds, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(booking_id) DO UPDATE SET
            firstname = excluded.firstname,
            lastname = excluded.lastname,
            totalprice = excluded.totalprice,
            depositpaid = excluded.depositpaid,
            checkin = excluded.checkin,
            checkout = excluded.checkout,
            additionalneeds = excluded.additionalneeds,
            status = excluded.status
        """,
        (
            booking_id,
            booking["firstname"],
            booking["lastname"],
            int(booking["totalprice"]),
            1 if booking["depositpaid"] else 0,
            dates["checkin"],
            dates["checkout"],
            booking.get("additionalneeds", ""),
            status,
        ),
    )
    conn.commit()
