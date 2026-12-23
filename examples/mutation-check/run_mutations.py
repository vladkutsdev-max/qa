#!/usr/bin/env python3
"""Run 4 deterministic code mutations against examples/mutation-check/ to score assertion strength."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

MUTATION_DIR = Path(__file__).resolve().parent

MUTATIONS: list[dict[str, str]] = [
    {
        "id": "MUT-01",
        "name": "Bypass RBAC ownership guard",
        "target": "if not is_owner:\n        raise PermissionError(\"Forbidden: caller does not own this order.\")",
        "replacement": "if False and not is_owner:\n        raise PermissionError(\"Forbidden: caller does not own this order.\")",
    },
    {
        "id": "MUT-02",
        "name": "Off-by-one zero-item boundary (<= to <)",
        "target": "if item_count <= 0:",
        "replacement": "if item_count < 0:",
    },
    {
        "id": "MUT-03",
        "name": "Allow negative subtotal",
        "target": "if subtotal_cents < 0:",
        "replacement": "if subtotal_cents < -100:",
    },
    {
        "id": "MUT-04",
        "name": "Truncate tax cents instead of half-up rounding",
        "target": "tax_cents = (subtotal_cents * tax_rate_bps + 5000) // 10000",
        "replacement": "tax_cents = (subtotal_cents * tax_rate_bps) // 10000",
    },
]


def run_mutation_suite() -> dict[str, Any]:
    """Verify baseline suite passes, then confirm each injected bug causes test failure."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copy2(MUTATION_DIR / "pricing.py", work / "pricing.py")
        shutil.copy2(MUTATION_DIR / "test_pricing.py", work / "test_pricing.py")

        baseline = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", str(work)],
            check=False,
            capture_output=True,
            text=True,
        )
        baseline_ok = baseline.returncode == 0

        original_src = (MUTATION_DIR / "pricing.py").read_text(encoding="utf-8")
        results: list[dict[str, Any]] = []

        for mut in MUTATIONS:
            mutated = original_src.replace(mut["target"], mut["replacement"], 1)
            if mutated == original_src:
                raise RuntimeError(f"Mutation {mut['id']} did not match pricing.py")
            (work / "pricing.py").write_text(mutated, encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", str(work)],
                check=False,
                capture_output=True,
                text=True,
            )
            killed = proc.returncode != 0
            results.append({"id": mut["id"], "name": mut["name"], "killed": killed})

        killed_count = sum(1 for r in results if r["killed"])
        return {
            "baseline_passed": baseline_ok,
            "mutants_killed": killed_count,
            "mutants_total": len(results),
            "mutation_score": round(killed_count / len(results), 2) if results else 0.0,
            "all_killed": baseline_ok and killed_count == len(results),
            "results": results,
        }


if __name__ == "__main__":
    import json

    report = run_mutation_suite()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["all_killed"] else 1)
