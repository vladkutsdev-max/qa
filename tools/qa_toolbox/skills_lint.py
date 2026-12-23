"""Agent Skills (agentskills.io) SKILL.md frontmatter & link validator."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and ((value[0] == '"' and value[-1] == '"') or (value[0] == "'" and value[-1] == "'")):
        return value[1:-1]
    return value


def parse_frontmatter(markdown_text: str) -> tuple[dict[str, Any], str]:
    """Parse YAML-style frontmatter from SKILL.md without external dependencies."""
    lines = markdown_text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("Missing opening '---' YAML frontmatter delimiter on line 1.")

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        raise ValueError("Missing closing '---' YAML frontmatter delimiter.")

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])

    data: dict[str, Any] = {}
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if raw.startswith((" ", "\t")):
            raise ValueError(f"Unexpected indentation in frontmatter: '{raw}'")
        if ":" not in raw:
            raise ValueError(f"Invalid frontmatter line (missing ':'): '{raw}'")

        key, rest = raw.split(":", 1)
        key = key.strip()
        rest_stripped = rest.strip()

        if rest_stripped in {">", ">-", "|", "|-"}:
            block_lines: list[str] = []
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith((" ", "\t")) or not fm_lines[i].strip()):
                block_lines.append(fm_lines[i].strip())
                i += 1
            joiner = " " if rest_stripped.startswith(">") else "\n"
            data[key] = joiner.join(part for part in block_lines if part).strip()
            continue

        if rest_stripped == "":
            nested: dict[str, str] = {}
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith((" ", "\t")) or not fm_lines[i].strip()):
                sub = fm_lines[i].strip()
                if sub and not sub.startswith("#"):
                    if ":" not in sub:
                        raise ValueError(f"Invalid nested mapping under '{key}': '{sub}'")
                    sk, sv = sub.split(":", 1)
                    nested[sk.strip()] = _strip_quotes(sv)
                i += 1
            data[key] = nested
            continue

        data[key] = _strip_quotes(rest_stripped)
        i += 1

    return data, body


def validate_skill_dir(skill_dir: Path) -> list[str]:
    """Validate a single skill folder against the Agent Skills specification."""
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{skill_dir.name}: missing SKILL.md"]

    text = skill_md.read_text(encoding="utf-8")
    line_count = len(text.splitlines())
    if line_count > 500:
        errors.append(f"{skill_dir.name}: SKILL.md has {line_count} lines (recommended <= 500)")

    try:
        fm, body = parse_frontmatter(text)
    except ValueError as exc:
        return [f"{skill_dir.name}: {exc}"]

    name = fm.get("name")
    if not isinstance(name, str) or not name:
        errors.append(f"{skill_dir.name}: missing required 'name' field")
    else:
        if len(name) > 64:
            errors.append(f"{skill_dir.name}: 'name' exceeds 64 chars ({len(name)})")
        if not _NAME_RE.match(name):
            errors.append(f"{skill_dir.name}: invalid 'name' '{name}' (use lowercase a-z, 0-9, single hyphens)")
        if name != skill_dir.name:
            errors.append(f"{skill_dir.name}: 'name' '{name}' must match directory name '{skill_dir.name}'")

    desc = fm.get("description")
    if not isinstance(desc, str) or not desc.strip():
        errors.append(f"{skill_dir.name}: missing required non-empty 'description' field")
    elif len(desc) > 1024:
        errors.append(f"{skill_dir.name}: 'description' exceeds 1024 chars ({len(desc)})")

    compat = fm.get("compatibility")
    if compat is not None and (not isinstance(compat, str) or not (1 <= len(compat) <= 500)):
        errors.append(f"{skill_dir.name}: 'compatibility' must be 1-500 chars when set")

    # Verify relative markdown links resolve inside the skill folder
    for match in _LINK_RE.finditer(body):
        target = match.group(1).strip()
        if target.startswith(("http://", "https://", "#", "mailto:")):
            continue
        clean_target = target.split("#", 1)[0]
        if not clean_target:
            continue
        resolved = (skill_dir / clean_target).resolve()
        try:
            resolved.relative_to(skill_dir.resolve())
        except ValueError:
            errors.append(f"{skill_dir.name}: relative link '{target}' escapes skill directory")
            continue
        if not resolved.exists():
            errors.append(f"{skill_dir.name}: broken relative link '{target}'")

    return errors


def validate_skills_dir(skills_root: str | Path) -> dict[str, Any]:
    """Validate all subdirectories under skills_root."""
    root = Path(skills_root)
    if not root.is_dir():
        raise FileNotFoundError(f"Skills directory not found: {root}")

    skill_dirs = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    all_errors: list[str] = []
    results: list[dict[str, Any]] = []

    for sdir in skill_dirs:
        errs = validate_skill_dir(sdir)
        all_errors.extend(errs)
        results.append({"skill": sdir.name, "valid": len(errs) == 0, "errors": errs})

    return {
        "skills_root": str(root),
        "skills_checked": len(skill_dirs),
        "valid": len(all_errors) == 0 and len(skill_dirs) > 0,
        "errors": all_errors,
        "results": results,
    }


def validate_manifest_schemas(qa_root: str | Path) -> dict[str, Any]:
    """Verify plugin.json and packs/*.json carry a supported schema_version ('1.0')."""
    import json

    root = Path(qa_root)
    targets = [root / "plugin.json", *sorted((root / "packs").glob("*.json"))]
    errors: list[str] = []
    checked = 0

    for path in targets:
        if not path.is_file():
            continue
        checked += 1
        data = json.loads(path.read_text(encoding="utf-8"))
        sv = data.get("schema_version")
        if sv != "1.0":
            errors.append(f"{path.name}: expected schema_version='1.0', got {sv!r}")

    return {"valid": not errors and checked > 0, "manifests_checked": checked, "errors": errors}
