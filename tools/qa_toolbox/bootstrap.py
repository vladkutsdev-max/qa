"""Project stack auto-detection and environment health (--doctor) diagnostics."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .scanner import discover_project
from .skills_lint import validate_skills_dir


def detect_project_profile(target_dir: str | Path) -> dict[str, Any]:
    """Inspect target_dir via deep multi-domain scanner and return profile dict."""
    qa_root = Path(__file__).resolve().parents[2]
    report = discover_project(target_dir, qa_root=qa_root)
    signals = list(
        dict.fromkeys(
            [
                *report.languages,
                *report.frameworks,
                *report.test_runners,
                *report.api_protocols,
                *report.domain_verticals,
            ]
        )
    )
    return {
        "target_dir": report.target_dir,
        "signals": signals,
        "recommended_packs": report.recommended_packs,
        "recommended_skills": report.recommended_skills,
        "recommended_templates": report.recommended_templates,
        "recommended_mcp_preset": report.recommended_mcp_preset,
        "uncovered_technologies": report.uncovered_technologies,
        "discovery": report.model_dump(),
    }


def _check_mcp_handshake(server_script: Path) -> tuple[bool, str]:
    if not server_script.is_file():
        return False, f"Missing MCP server at {server_script}"
    payload = "\n".join(
        [
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-11-25",
                        "capabilities": {},
                        "clientInfo": {"name": "qa-doctor", "version": "0.1.0"},
                    },
                }
            ),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
        ]
    ) + "\n"
    try:
        proc = subprocess.run(
            [sys.executable, str(server_script)],
            input=payload,
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        lines = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
        if len(lines) != 2:
            return False, f"Expected 2 JSON-RPC responses, got {len(lines)}"
        tools = lines[1].get("result", {}).get("tools", [])
        return True, f"Handshake OK ({len(tools)} tools exposed)"
    except Exception as exc:  # noqa: BLE001
        return False, f"Handshake failed: {exc}"


def run_doctor(qa_root: str | Path, target_dir: str | Path = ".") -> dict[str, Any]:
    """Run health checks on the QA toolkit environment and target workspace hygiene."""
    qa_path = Path(qa_root).resolve()
    target_path = Path(target_dir).resolve()
    checks: list[dict[str, Any]] = []

    py_ok = sys.version_info >= (3, 10)
    checks.append(
        {
            "name": "python_version",
            "ok": py_ok,
            "detail": f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        }
    )

    for cmd_name, required in (("git", True), ("node", False), ("npx", False)):
        found = shutil.which(cmd_name) is not None
        checks.append(
            {
                "name": f"cli_{cmd_name}",
                "ok": found or not required,
                "warning": (not found and not required),
                "detail": shutil.which(cmd_name) or "not found on PATH",
            }
        )

    skills_report = validate_skills_dir(qa_path / "skills")
    checks.append(
        {
            "name": "skills_spec",
            "ok": skills_report["valid"],
            "detail": f"{skills_report['skills_checked']} skills checked; errors={len(skills_report['errors'])}",
        }
    )

    mcp_ok, mcp_detail = _check_mcp_handshake(qa_path / "mcp" / "servers" / "qa-toolbox-mcp" / "server.py")
    checks.append({"name": "mcp_server_handshake", "ok": mcp_ok, "detail": mcp_detail})

    hooks_file = qa_path / "hooks.json"
    hooks_ok = hooks_file.is_file()
    if hooks_ok:
        try:
            json.loads(hooks_file.read_text(encoding="utf-8"))
            hooks_detail = "hooks.json valid JSON"
        except json.JSONDecodeError as exc:
            hooks_ok = False
            hooks_detail = f"Invalid hooks.json: {exc}"
    else:
        hooks_detail = "Missing hooks.json"
    checks.append({"name": "hooks_config", "ok": hooks_ok, "detail": hooks_detail})

    # Target git hygiene check: flag tracked .env or .har files
    hygiene_ok = True
    hygiene_detail = "No tracked .env or .har files detected"
    if (target_path / ".git").exists() and shutil.which("git"):
        ls_files = subprocess.run(
            ["git", "-C", str(target_path), "ls-files"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if ls_files.returncode == 0:
            risky = [
                f
                for f in ls_files.stdout.splitlines()
                if (Path(f).name == ".env" or f.endswith(".har")) and not f.endswith(".example")
            ]
            if risky:
                hygiene_ok = False
                hygiene_detail = f"Tracked sensitive artifacts: {', '.join(risky[:5])}"
    checks.append({"name": "target_secret_hygiene", "ok": hygiene_ok, "detail": hygiene_detail})

    all_ok = all(item["ok"] for item in checks)
    return {
        "ok": all_ok,
        "qa_root": str(qa_path),
        "target_dir": str(target_path),
        "checks": checks,
    }
