"""Target module for deterministic assertion-quality / mutation-testing verification."""

from __future__ import annotations


def calculate_order_total(
    subtotal_cents: int,
    tax_rate_bps: int,
    is_owner: bool,
    item_count: int,
) -> dict[str, int]:
    """Authorize owner, validate order bounds, and compute half-up tax and final total in cents."""
    if not is_owner:
        raise PermissionError("Forbidden: caller does not own this order.")
    if item_count <= 0:
        raise ValueError("item_count must be at least 1.")
    if subtotal_cents < 0:
        raise ValueError("subtotal_cents must be non-negative.")

    # Half-up rounding over basis points (e.g., 800 bps = 8.00%)
    tax_cents = (subtotal_cents * tax_rate_bps + 5000) // 10000
    return {
        "subtotal_cents": subtotal_cents,
        "tax_cents": tax_cents,
        "total_cents": subtotal_cents + tax_cents,
    }
