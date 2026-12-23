"""Strict unit tests expected to catch auth, boundary, and rounding mutations."""

from __future__ import annotations

import unittest

from pricing import calculate_order_total


class TestPricingAssertions(unittest.TestCase):
    def test_enforces_owner_authorization(self) -> None:
        with self.assertRaises(PermissionError):
            calculate_order_total(subtotal_cents=2999, tax_rate_bps=800, is_owner=False, item_count=1)

    def test_rejects_zero_items_and_negative_subtotal(self) -> None:
        with self.assertRaises(ValueError):
            calculate_order_total(subtotal_cents=1000, tax_rate_bps=800, is_owner=True, item_count=0)
        with self.assertRaises(ValueError):
            calculate_order_total(subtotal_cents=-1, tax_rate_bps=800, is_owner=True, item_count=1)

    def test_rounds_tax_half_up_accurately(self) -> None:
        res = calculate_order_total(subtotal_cents=2999, tax_rate_bps=800, is_owner=True, item_count=1)
        self.assertEqual(res["tax_cents"], 240)
        self.assertEqual(res["total_cents"], 3239)


if __name__ == "__main__":
    unittest.main()
