"""Project stack auto-detection and environment health (--doctor) diagnostics."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from ._paths import resolve_qa_root
from .skills_lint import validate_skills_dir


def detect_project_profile(target_dir: str | Path) -> dict[str, Any]:
    """Inspect target_dir and recommend matching QA skills, templates, and MCP preset."""
    root = Path(target_dir)
    if not root.exists():
        raise FileNotFoundError(f"Target directory does not exist: {root}")

    signals: list[str] = []
    skills: list[str] = [
        "requirements-review",
        "pr-test-review",
        "bug-report-writer",
        "repo-qa-onboarding",
    ]
    templates: list[str] = []

    pkg_json_path = root / "package.json"
    has_node = pkg_json_path.is_file()
    pkg_deps: dict[str, Any] = {}
    if has_node:
        signals.append("node/package.json")
        try:
            pkg_data = json.loads(pkg_json_path.read_text(encoding="utf-8"))
            pkg_deps = {
                **(pkg_data.get("dependencies") or {}),
                **(pkg_data.get("devDependencies") or {}),
            }
        except json.JSONDecodeError:
            pass

    has_playwright = (
        "@playwright/test" in pkg_deps
        or any((root / cfg).is_file() for cfg in ("playwright.config.ts", "playwright.config.js", "playwright.config.mjs"))
    )
    has_web_ui = has_playwright or any(
        dep in pkg_deps for dep in ("react", "next", "vite", "vue", "svelte", "@angular/core", "cypress")
    )

    has_python = any((root / f).is_file() for f in ("pyproject.toml", "requirements.txt", "pytest.ini", "setup.py"))
    has_openapi = any(
        (root / f).is_file()
        for f in ("openapi.yaml", "openapi.yml", "openapi.json", "swagger.yaml", "swagger.json")
    ) or any(root.glob("**/openapi*.y*ml"))
    has_api_node = any(dep in pkg_deps for dep in ("express", "fastify", "@nestjs/core", "hono", "koa"))
    has_k6 = (root / "k6").is_dir() or any(root.glob("*.k6.js"))
    has_php_magento = (root / "composer.json").is_file() or (root / "app" / "code").is_dir()
    has_dotnet = any(root.glob("*.sln")) or any(root.glob("*.csproj")) or any(root.glob("*/*.csproj"))
    has_java = (root / "pom.xml").is_file() or (root / "build.gradle").is_file() or (root / "build.gradle.kts").is_file()
    has_go = (root / "go.mod").is_file()

    if has_playwright:
        signals.append("playwright")
    if has_web_ui:
        signals.append("web-frontend")
        skills.extend(["playwright-e2e", "flaky-test-triage"])
        if not any((root / cfg).is_file() for cfg in ("playwright.config.ts", "playwright.config.js", "playwright.config.mjs")):
            templates.append("playwright-ts")

    if has_python:
        signals.append("python")
        if not (root / "pyproject.toml").is_file() and not (root / "tests").is_dir():
            templates.append("api-pytest")

    if has_php_magento:
        signals.append("php/magento")
        skills.extend(["playwright-e2e", "api-contract-audit"])
    if has_dotnet:
        signals.append("dotnet")
    if has_java:
        signals.append("java")
        skills.append("api-contract-audit")
    if has_go:
        signals.append("go")
        skills.append("api-contract-audit")

    if has_openapi:
        signals.append("openapi")
    if has_api_node:
        signals.append("node-api")
    if has_python or has_openapi or has_api_node:
        skills.append("api-contract-audit")

    if has_k6:
        signals.append("k6")
    if not (root / ".github" / "workflows").is_dir():
        templates.append("github-actions")

    dedup_skills = list(dict.fromkeys(skills))
    dedup_templates = list(dict.fromkeys(templates))

    if has_web_ui and not (has_openapi or has_python):
        mcp_preset = "cli-first" if has_playwright else "web-qa"
    elif (has_python or has_openapi or has_api_node) and not has_web_ui:
        mcp_preset = "api-qa"
    else:
        mcp_preset = "web-qa" if has_web_ui else "cli-first"

    return {
        "target_dir": str(root.resolve()),
        "signals": signals,
        "recommended_skills": dedup_skills,
        "recommended_templates": dedup_templates,
        "recommended_mcp_preset": mcp_preset,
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
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError) as exc:
        return False, f"Handshake failed: {exc}"


def run_doctor(qa_root: str | Path | None = None, target_dir: str | Path = ".") -> dict[str, Any]:
    """Run health checks on the QA toolkit environment and target workspace hygiene."""
    qa_path = resolve_qa_root(qa_root)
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
            check=False,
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
