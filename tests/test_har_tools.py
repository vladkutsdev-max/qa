"""Unit tests for HAR sanitization and network inspection tools."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import inspect_har, sanitize_har

SAMPLE_JWT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"


def sample_har() -> dict:
    return {
        "log": {
            "version": "1.2",
            "entries": [
                {
                    "time": 1250.5,
                    "request": {
                        "method": "POST",
                        "url": f"https://api.example.test/v1/login?api_key=secret123&next=/home&token={SAMPLE_JWT}",
                        "headers": [
                            {"name": "Authorization", "value": f"Bearer {SAMPLE_JWT}"},
                            {"name": "Cookie", "value": "sid=abc999"},
                            {"name": "Content-Type", "value": "application/json"},
                        ],
                        "cookies": [{"name": "sid", "value": "abc999"}],
                        "queryString": [
                            {"name": "api_key", "value": "secret123"},
                            {"name": "next", "value": "/home"},
                        ],
                        "postData": {
                            "mimeType": "application/json",
                            "text": json.dumps(
                                {
                                    "email": "qa@example.test",
                                    "password": "super-secret-password",
                                    "custom_pin": "9876",
                                }
                            ),
                        },
                    },
                    "response": {
                        "status": 500,
                        "statusText": "Internal Server Error",
                        "headers": [{"name": "Set-Cookie", "value": "sid=new_cookie; HttpOnly"}],
                        "cookies": [{"name": "sid", "value": "new_cookie"}],
                        "content": {
                            "text": json.dumps(
                                {
                                    "error": "auth_failed",
                                    "access_token": SAMPLE_JWT,
                                    "debug_secret": "leak",
                                }
                            )
                        },
                    },
                },
                {
                    "time": 120.0,
                    "request": {
                        "method": "GET",
                        "url": "http://cdn.insecure.example/script.js",
                        "headers": [],
                        "cookies": [],
                        "queryString": [],
                    },
                    "response": {
                        "status": 200,
                        "statusText": "OK",
                        "headers": [],
                        "cookies": [],
                        "content": {"text": "console.log('ok');"},
                    },
                },
            ],
        }
    }


class TestHarTools(unittest.TestCase):
    def test_sanitize_har_redacts_secrets_and_preserves_input(self) -> None:
        raw = sample_har()
        cleaned, stats = sanitize_har(raw, extra_sensitive_keys=["custom_pin"])

        self.assertIn("super-secret-password", raw["log"]["entries"][0]["request"]["postData"]["text"])

        entry0 = cleaned["log"]["entries"][0]
        req_headers = {h["name"]: h["value"] for h in entry0["request"]["headers"]}
        self.assertEqual(req_headers["Authorization"], "[REDACTED]")
        self.assertEqual(req_headers["Cookie"], "[REDACTED]")
        self.assertEqual(req_headers["Content-Type"], "application/json")

        self.assertEqual(entry0["request"]["cookies"][0]["value"], "[REDACTED]")
        self.assertEqual(entry0["response"]["cookies"][0]["value"], "[REDACTED]")
        self.assertNotIn("secret123", entry0["request"]["url"])
        self.assertNotIn(SAMPLE_JWT, entry0["request"]["url"])
        self.assertIn("next=%2Fhome", entry0["request"]["url"])

        req_body = json.loads(entry0["request"]["postData"]["text"])
        self.assertEqual(req_body["email"], "qa@example.test")
        self.assertEqual(req_body["password"], "[REDACTED]")
        self.assertEqual(req_body["custom_pin"], "[REDACTED]")

        resp_body = json.loads(entry0["response"]["content"]["text"])
        self.assertEqual(resp_body["access_token"], "[REDACTED]")
        self.assertGreater(stats["headers_redacted"], 0)
        self.assertGreater(stats["body_fields_redacted"], 0)

    def test_inspect_har_surfaces_errors_slow_mixed_and_leaks(self) -> None:
        report = inspect_har(sample_har(), slow_ms=1000.0)
        self.assertEqual(report["total_entries"], 2)
        self.assertEqual(len(report["http_errors"]), 1)
        self.assertEqual(report["http_errors"][0]["status"], 500)
        self.assertEqual(len(report["slow_requests"]), 1)
        self.assertEqual(len(report["mixed_content"]), 1)
        self.assertGreaterEqual(len(report["potential_leaks"]), 2)
        self.assertNotIn("secret123", report["http_errors"][0]["url"])


if __name__ == "__main__":
    unittest.main()
