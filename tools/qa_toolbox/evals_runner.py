"""Deterministic skill trigger-routing and quality-fixture evaluation runner."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .diff_risk import analyze_git_diff_risk
from .skills_lint import parse_frontmatter

_WORD_RE = re.compile(r"[a-z0-9]{2,}")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "this",
        "that",
        "from",
        "into",
        "when",
        "use",
        "are",
        "our",
        "your",
        "new",
        "how",
    }
)


def _tokenize(text: str) -> set[str]:
    tokens = set(_WORD_RE.findall(text.lower())) - _STOPWORDS
    expanded: set[str] = set(tokens)
    for tok in tokens:
        if len(tok) > 4 and tok.endswith("s"):
            expanded.add(tok[:-1])
        if len(tok) > 5 and tok.endswith("ing"):
            expanded.add(tok[:-3])
        if len(tok) > 4 and tok.endswith("ed"):
            expanded.add(tok[:-2])
    return expanded


def _score_prompt_against_skill(prompt: str, skill_name: str, description: str) -> float:
    prompt_tokens = _tokenize(prompt)
    name_tokens = _tokenize(skill_name.replace("-", " "))
    desc_tokens = _tokenize(description)

    name_overlap = len(prompt_tokens & name_tokens) * 2.5
    desc_overlap = len(prompt_tokens & desc_tokens)
    exact_phrase = 3.0 if skill_name.replace("-", " ") in prompt.lower() else 0.0
    return name_overlap + desc_overlap + exact_phrase


def _load_trigger_cases(skills_dir: Path, evals_dir: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    triggers_dir = evals_dir / "triggers"
    if triggers_dir.is_dir():
        for path in sorted(triggers_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            cases.extend(data.get("cases", []))

    # Also support optional self-contained skills/<name>/evals.json
    for sdir in sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
        local_eval = sdir / "evals.json"
        if local_eval.is_file():
            data = json.loads(local_eval.read_text(encoding="utf-8"))
            cases.extend(data.get("cases", []))

    legacy = evals_dir / "trigger_evals.json"
    if not cases and legacy.is_file():
        data = json.loads(legacy.read_text(encoding="utf-8"))
        cases.extend(data.get("cases", []))

    return cases


def run_skill_evals(qa_root: str | Path) -> dict[str, Any]:
    """Run deterministic trigger-routing and seeded quality-fixture evaluations."""
    root = Path(qa_root).resolve()
    skills_dir = root / "skills"
    evals_dir = root / "evals"

    skills_meta: dict[str, str] = {}
    for sdir in sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
        skill_md = sdir / "SKILL.md"
        fm, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        skills_meta[str(fm["name"])] = str(fm["description"])

    cases = _load_trigger_cases(skills_dir, evals_dir)

    covered_skills = {c["expected_skill"] for c in cases}
    missing_coverage = sorted(set(skills_meta.keys()) - covered_skills)

    trigger_results: list[dict[str, Any]] = []
    for case in cases:
        prompt = case["prompt"]
        expected = case["expected_skill"]
        scores = {
            sname: _score_prompt_against_skill(prompt, sname, sdesc)
            for sname, sdesc in skills_meta.items()
        }
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        predicted = ranked[0][0] if ranked else ""
        passed = predicted == expected
        trigger_results.append(
            {
                "id": case["id"],
                "expected": expected,
                "predicted": predicted,
                "passed": passed,
                "top_scores": ranked[:3],
            }
        )

    quality_dir = evals_dir / "quality_evals"
    rubric_paths = sorted(quality_dir.glob("*_rubric.json"))
    quality_cases: list[dict[str, Any]] = []

    for rpath in rubric_paths:
        rubric = json.loads(rpath.read_text(encoding="utf-8"))
        diff_text = (quality_dir / rubric["diff_file"]).read_text(encoding="utf-8")
        diff_analysis = analyze_git_diff_risk(diff_text=diff_text)

        actual_tags = {tag for area in diff_analysis["high_risk_areas"] for tag in area["tags"]}
        actual_rules = {ap["rule"] for ap in diff_analysis["test_antipatterns"]}

        checks: dict[str, bool] = {
            "overall_risk_match": diff_analysis["overall_risk"] == rubric["expected_overall_risk"],
            "tags_match": set(rubric.get("expected_tags", [])).issubset(actual_tags),
            "antipatterns_match": set(rubric.get("expected_antipattern_rules", [])).issubset(actual_rules),
            "recommended_skills_match": set(rubric.get("expected_recommended_skills", [])).issubset(
                set(diff_analysis["recommended_skills"])
            ),
        }
        if "expected_missing_test_changes" in rubric:
            checks["missing_test_match"] = (
                diff_analysis["missing_test_changes"] == bool(rubric["expected_missing_test_changes"])
            )
        if "expected_secret_alerts_min" in rubric:
            checks["secret_alert_match"] = (
                len(diff_analysis["secret_alerts"]) >= int(rubric["expected_secret_alerts_min"])
            )

        quality_cases.append(
            {
                "rubric": rpath.name,
                "diff_file": rubric["diff_file"],
                "passed": all(checks.values()),
                "checks": checks,
            }
        )

    triggers_passed = sum(1 for r in trigger_results if r["passed"])
    quality_passed_count = sum(1 for q in quality_cases if q["passed"])
    all_quality_ok = bool(quality_cases) and quality_passed_count == len(quality_cases)
    all_ok = (
        not missing_coverage
        and triggers_passed == len(trigger_results)
        and all_quality_ok
    )

    first_checks = quality_cases[0]["checks"] if quality_cases else {}

    return {
        "ok": all_ok,
        "skills_count": len(skills_meta),
        "missing_trigger_coverage": missing_coverage,
        "trigger_evals": {
            "passed": triggers_passed,
            "total": len(trigger_results),
            "results": trigger_results,
        },
        "quality_evals": {
            "passed": all_quality_ok,
            "cases_passed": quality_passed_count,
            "cases_total": len(quality_cases),
            "checks": first_checks,
            "cases": quality_cases,
        },
    }
