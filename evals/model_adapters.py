"""Lightweight provider configuration registry for multi-model skill evaluation benchmarks."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelProviderConfig:
    provider_id: str
    model_name: str
    command_hint: str
    deterministic: bool
    notes: str


DEFAULT_MODEL_PROVIDERS: tuple[ModelProviderConfig, ...] = (
    ModelProviderConfig(
        provider_id="deterministic-baseline",
        model_name="token-overlap + diff_risk rubric",
        command_hint="python3 tools/eval-skills",
        deterministic=True,
        notes="Zero-network baseline executed in CI on every PR (100% reproducible, $0.00 cost).",
    ),
    ModelProviderConfig(
        provider_id="anthropic-claude",
        model_name="claude-sonnet-4",
        command_hint="claude -p <prompt> --append-system-prompt skills/<name>/SKILL.md",
        deterministic=False,
        notes="Interactive A/B rubric run (Skill OFF vs ON) tracked via tools/qa-budget.",
    ),
    ModelProviderConfig(
        provider_id="google-gemini",
        model_name="gemini-2.5-flash",
        command_hint="gemini -p <prompt> (with .agents/skills enabled)",
        deterministic=False,
        notes="Low-latency cross-vendor parity check tracked via tools/qa-budget.",
    ),
    ModelProviderConfig(
        provider_id="ollama-local",
        model_name="ollama/qwen2.5-coder:14b",
        command_hint="ollama run qwen2.5-coder:14b < eval_prompt.txt",
        deterministic=False,
        notes="Air-gapped open-weights fallback ($0.00 external API cost).",
    ),
)
