"""Token, estimated cost, and wall-clock latency budget guard for AI QA workflows."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Transparent reference rates in USD per 1M tokens (input, output)
MODEL_PRICING_PER_1M_USD: dict[str, tuple[float, float]] = {
    "claude-sonnet-4": (3.00, 15.00),
    "claude-haiku-3.5": (0.80, 4.00),
    "gemini-2.5-pro": (1.25, 10.00),
    "gemini-2.5-flash": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "ollama/local": (0.00, 0.00),
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate USD cost for a single AI run given model name and token counts."""
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("Token counts must be non-negative.")
    key = model.strip().lower()
    in_rate, out_rate = MODEL_PRICING_PER_1M_USD.get(key, (3.00, 15.00))
    cost = (input_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate
    return round(cost, 6)


def evaluate_run_budget(
    model: str,
    input_tokens: int,
    output_tokens: int,
    duration_ms: float,
    max_cost_usd: float = 0.15,
    max_latency_ms: float = 15000.0,
    warn_ratio: float = 0.8,
    skill: str = "",
) -> dict[str, Any]:
    """Evaluate an AI workflow invocation against cost and latency budgets."""
    if duration_ms < 0:
        raise ValueError("duration_ms must be non-negative.")
    if max_cost_usd <= 0 or max_latency_ms <= 0:
        raise ValueError("Budget thresholds must be positive.")

    est_cost = estimate_cost_usd(model, input_tokens, output_tokens)
    cost_ratio = round(est_cost / max_cost_usd, 3)
    latency_ratio = round(duration_ms / max_latency_ms, 3)

    violations: list[str] = []
    warnings: list[str] = []

    if est_cost > max_cost_usd:
        violations.append(f"Cost ${est_cost:.4f} exceeded budget cap ${max_cost_usd:.4f}.")
    elif cost_ratio >= warn_ratio:
        warnings.append(f"Cost ${est_cost:.4f} reached {int(cost_ratio * 100)}% of cap ${max_cost_usd:.4f}.")

    if duration_ms > max_latency_ms:
        violations.append(f"Latency {duration_ms:.0f}ms exceeded budget cap {max_latency_ms:.0f}ms.")
    elif latency_ratio >= warn_ratio:
        warnings.append(f"Latency {duration_ms:.0f}ms reached {int(latency_ratio * 100)}% of cap {max_latency_ms:.0f}ms.")

    if violations:
        status = "EXCEEDED"
    elif warnings:
        status = "WARN"
    else:
        status = "OK"

    return {
        "recorded_at": datetime.now(UTC).isoformat(),
        "skill": skill,
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "duration_ms": float(duration_ms),
        "estimated_cost_usd": est_cost,
        "max_cost_usd": max_cost_usd,
        "max_latency_ms": max_latency_ms,
        "cost_ratio": cost_ratio,
        "latency_ratio": latency_ratio,
        "status": status,
        "within_budget": not violations,
        "warnings": warnings,
        "violations": violations,
    }


def record_budget_event(event: dict[str, Any], log_path: str | Path = ".qa-budget-log.jsonl") -> Path:
    """Append a structured budget telemetry record as one JSONL line."""
    target = Path(log_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event) + "\n")
    return target


def summarize_budget_log(log_path: str | Path = ".qa-budget-log.jsonl") -> dict[str, Any]:
    """Aggregate total tokens, total cost, p95-style max latency, and violations from JSONL log."""
    path = Path(log_path)
    if not path.is_file():
        return {"runs": 0, "total_tokens": 0, "total_cost_usd": 0.0, "exceeded_runs": 0, "avg_duration_ms": 0.0}

    records = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not records:
        return {"runs": 0, "total_tokens": 0, "total_cost_usd": 0.0, "exceeded_runs": 0, "avg_duration_ms": 0.0}

    total_tokens = sum(int(r.get("total_tokens", 0)) for r in records)
    total_cost = round(sum(float(r.get("estimated_cost_usd", 0.0)) for r in records), 6)
    avg_dur = round(sum(float(r.get("duration_ms", 0.0)) for r in records) / len(records), 2)
    exceeded = sum(1 for r in records if not r.get("within_budget", True))
    return {
        "runs": len(records),
        "total_tokens": total_tokens,
        "total_cost_usd": total_cost,
        "exceeded_runs": exceeded,
        "avg_duration_ms": avg_dur,
    }
