#!/usr/bin/env python3
"""Cross-platform (Linux, macOS, Windows) installer for the QA Engineering Toolkit."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

QA_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QA_ROOT / "tools"))

from qa_toolbox.bootstrap import detect_project_profile, run_doctor  # noqa: E402
from qa_toolbox.hydrator import run_ai_hydration, write_hydration_scaffolding  # noqa: E402
from qa_toolbox.scanner import discover_project  # noqa: E402

_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

AGENT_SKILL_DIRS = {
    "agents": Path(".agents") / "skills",
    "claude": Path(".claude") / "skills",
    "cursor": Path(".cursor") / "skills",
    "copilot": Path(".github") / "skills",
    "codex": Path(".codex") / "skills",
}


def _validate_slug(value: str, label: str) -> str:
    cleaned = value.strip()
    if not _SLUG_RE.match(cleaned):
        raise ValueError(f"Invalid {label} '{value}': must match ^[a-z0-9]+(-[a-z0-9]+)*$")
    return cleaned


def _python_cmd_name() -> str:
    return "python" if os.name == "nt" else "python3"


def _copy_or_symlink(
    src: Path,
    dest: Path,
    *,
    is_dir: bool,
    symlink_target: str | Path | None = None,
    use_symlink: bool = False,
    force: bool = False,
    dry_run: bool = False,
) -> None:
    if dest.exists() or dest.is_symlink():
        if not force:
            print(f"[skip] {dest} already exists (pass --force to overwrite)")
            return
        print(f"[overwrite] {dest}")
        if not dry_run:
            if dest.is_symlink() or dest.is_file():
                dest.unlink()
            else:
                shutil.rmtree(dest)

    if use_symlink:
        target_ref = symlink_target if symlink_target is not None else src
        print(f"[symlink] {target_ref} -> {dest}")
        if dry_run:
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.symlink(str(target_ref), str(dest), target_is_directory=is_dir)
            return
        except (OSError, NotImplementedError) as exc:
            print(f"[copy-fallback] symlink unavailable ({exc}); copying instead -> {dest}")

    print(f"[copy] {src} -> {dest}")
    if dry_run:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    if is_dir:
        shutil.copytree(src, dest)
    else:
        shutil.copy2(src, dest)


def list_available() -> None:
    print("Skills:")
    for d in sorted((QA_ROOT / "skills").iterdir()):
        if d.is_dir() and not d.name.startswith("."):
            print(f"  - {d.name}")
    print("\nPacks:")
    packs_dir = QA_ROOT / "packs"
    if packs_dir.is_dir():
        for f in sorted(packs_dir.glob("*.json")):
            print(f"  - {f.stem}")
    print("\nTemplates:")
    for d in sorted((QA_ROOT / "templates").iterdir()):
        if d.is_dir() and not d.name.startswith("."):
            print(f"  - {d.name}")
    print("\nMCP Presets:")
    for f in sorted((QA_ROOT / "mcp" / "presets").glob("*.mcp.json")):
        print(f"  - {f.name[:-9]}")


def _load_pack(pack_name: str) -> dict[str, Any]:
    slug = _validate_slug(pack_name, "pack")
    pack_file = QA_ROOT / "packs" / f"{slug}.json"
    if not pack_file.is_file():
        raise FileNotFoundError(f"Unknown pack '{slug}'")
    return json.loads(pack_file.read_text(encoding="utf-8"))


def install(args: argparse.Namespace) -> int:
    if args.list:
        list_available()
        return 0

    if args.doctor:
        report = run_doctor(QA_ROOT, target_dir=args.target)
        for check in report["checks"]:
            status = "WARN" if check.get("warning") else ("PASS" if check["ok"] else "FAIL")
            print(f"[{status}] {check['name']}: {check['detail']}")
        print(f"\nDoctor overall ok={report['ok']}")
        return 0 if report["ok"] else 1

    skills: list[str] = []
    if args.skills:
        if args.skills.strip() == "all":
            skills = sorted(
                d.name for d in (QA_ROOT / "skills").iterdir() if d.is_dir() and not d.name.startswith(".")
            )
        else:
            skills = [_validate_slug(s, "skill") for s in args.skills.split(",") if s.strip()]

    templates: list[str] = []
    for raw_t in args.template or []:
        for t in raw_t.split(","):
            if t.strip():
                templates.append(_validate_slug(t, "template"))

    mcp_preset = _validate_slug(args.mcp, "mcp preset") if args.mcp else ""
    install_agents_md = bool(args.agents_md)
    install_hooks = bool(args.hooks)
    auto_mode = bool(args.auto or args.hydrate)

    for raw_p in args.pack or []:
        for p in raw_p.split(","):
            if not p.strip():
                continue
            pdata = _load_pack(p)
            for s in pdata.get("skills") or []:
                skills.append(_validate_slug(s, "skill"))
            for t in pdata.get("templates") or []:
                templates.append(_validate_slug(t, "template"))
            if not mcp_preset and pdata.get("mcp_preset"):
                mcp_preset = _validate_slug(str(pdata["mcp_preset"]), "mcp preset")
            if pdata.get("hooks"):
                install_hooks = True
            if pdata.get("agents_md"):
                install_agents_md = True

    target_path = Path(args.target)
    if not args.dry_run:
        target_path.mkdir(parents=True, exist_ok=True)
    target_abs = target_path.resolve()

    discovery_report = None
    if auto_mode:
        if not target_abs.is_dir():
            raise FileNotFoundError(f"--auto/--hydrate requires an existing target directory: {target_abs}")
        discovery_report = discover_project(target_abs, qa_root=QA_ROOT)
        profile = detect_project_profile(target_abs)
        print(f"[auto-detect] signals={', '.join(profile['signals']) or 'generic'}")
        if discovery_report.uncovered_technologies:
            print(f"[uncovered-tech] {', '.join(discovery_report.uncovered_technologies)}")
        if not skills:
            skills = list(profile["recommended_skills"])
        if not mcp_preset:
            mcp_preset = str(profile["recommended_mcp_preset"])
        if not templates:
            templates = list(profile["recommended_templates"])
        install_agents_md = True
        install_hooks = True

    if (
        not auto_mode
        and not skills
        and not templates
        and not mcp_preset
        and not install_agents_md
        and not install_hooks
        and not args.playwright_agents
    ):
        print("Nothing to install. Pass --auto, --hydrate, --pack, --skills, --template, --mcp, --hooks, or --list.")
        return 1

    skills = list(dict.fromkeys(skills))
    templates = list(dict.fromkeys(templates))

    # 1. Install skills
    if skills:
        if args.agent == "all":
            canonical_root = target_abs / ".agents" / "skills"
            if not args.dry_run:
                canonical_root.mkdir(parents=True, exist_ok=True)
            for sname in skills:
                src_skill = QA_ROOT / "skills" / sname
                if not src_skill.is_dir():
                    raise FileNotFoundError(f"Unknown skill '{sname}'")
                canonical_dest = canonical_root / sname
                _copy_or_symlink(
                    src_skill,
                    canonical_dest,
                    is_dir=True,
                    use_symlink=args.symlink,
                    force=args.force,
                    dry_run=args.dry_run,
                )
                for mirror_key in ("claude", "cursor", "copilot", "codex"):
                    mirror_dest = target_abs / AGENT_SKILL_DIRS[mirror_key] / sname
                    rel_link = Path("..") / ".." / ".agents" / "skills" / sname
                    _copy_or_symlink(
                        src_skill,
                        mirror_dest,
                        is_dir=True,
                        symlink_target=rel_link,
                        use_symlink=True,
                        force=args.force,
                        dry_run=args.dry_run,
                    )
        else:
            if args.agent not in AGENT_SKILL_DIRS:
                raise ValueError(f"Unsupported --agent '{args.agent}'")
            dest_root = target_abs / AGENT_SKILL_DIRS[args.agent]
            if not args.dry_run:
                dest_root.mkdir(parents=True, exist_ok=True)
            for sname in skills:
                src_skill = QA_ROOT / "skills" / sname
                if not src_skill.is_dir():
                    raise FileNotFoundError(f"Unknown skill '{sname}'")
                _copy_or_symlink(
                    src_skill,
                    dest_root / sname,
                    is_dir=True,
                    use_symlink=args.symlink,
                    force=args.force,
                    dry_run=args.dry_run,
                )

    # 2. Install templates
    for tpl in templates:
        src_tpl = QA_ROOT / "templates" / tpl
        if not src_tpl.is_dir():
            raise FileNotFoundError(f"Unknown template '{tpl}'")
        if tpl == "github-actions":
            wf_dir = target_abs / ".github" / "workflows"
            print(f"[copy] github-actions workflows -> {wf_dir}")
            if not args.dry_run:
                wf_dir.mkdir(parents=True, exist_ok=True)
                for wf in sorted(src_tpl.glob("*.yml")):
                    _copy_or_symlink(wf, wf_dir / wf.name, is_dir=False, force=args.force, dry_run=False)
        else:
            print(f"[copy] template {tpl} -> {target_abs}")
            for src_file in sorted(p for p in src_tpl.rglob("*") if p.is_file()):
                rel = src_file.relative_to(src_tpl)
                _copy_or_symlink(src_file, target_abs / rel, is_dir=False, force=args.force, dry_run=args.dry_run)

    # 3. Install MCP preset
    if mcp_preset:
        src_mcp = QA_ROOT / "mcp" / "presets" / f"{mcp_preset}.mcp.json"
        if not src_mcp.is_file():
            raise FileNotFoundError(f"Unknown MCP preset '{mcp_preset}'")
        dest_mcp = target_abs / ".mcp.json"
        if dest_mcp.exists() and not args.force:
            print(f"[skip] {dest_mcp} already exists (pass --force to overwrite)")
        else:
            print(f"[install] {src_mcp} -> {dest_mcp}")
            if not args.dry_run:
                mcp_data = json.loads(src_mcp.read_text(encoding="utf-8"))
                qa_box = mcp_data.get("mcpServers", {}).get("qa-toolbox")
                if isinstance(qa_box, dict):
                    qa_box["command"] = _python_cmd_name()
                    qa_box["args"] = [str(QA_ROOT / "mcp" / "servers" / "qa-toolbox-mcp" / "server.py")]
                dest_mcp.write_text(json.dumps(mcp_data, indent=2) + "\n", encoding="utf-8")

    # 4. Install AGENTS.md (+ cross-tool links when --agent all)
    if install_agents_md:
        src_agents = QA_ROOT / "AGENTS.md"
        dest_agents = target_abs / "AGENTS.md"
        _copy_or_symlink(src_agents, dest_agents, is_dir=False, force=args.force, dry_run=args.dry_run)
        if args.agent == "all":
            for dest_rel, link_rel in (
                (Path("CLAUDE.md"), Path("AGENTS.md")),
                (Path(".github") / "copilot-instructions.md", Path("..") / "AGENTS.md"),
            ):
                _copy_or_symlink(
                    src_agents,
                    target_abs / dest_rel,
                    is_dir=False,
                    symlink_target=link_rel,
                    use_symlink=True,
                    force=args.force,
                    dry_run=args.dry_run,
                )

    # 5. Install QA Guard hooks
    if install_hooks:
        dest_agents_dir = target_abs / ".agents"
        dest_hooks_json = dest_agents_dir / "hooks.json"
        dest_guard = dest_agents_dir / "hooks" / "qa_guard.py"
        if dest_hooks_json.exists() and not args.force:
            print(f"[skip] {dest_hooks_json} already exists (pass --force to overwrite)")
        else:
            print(f"[install] hooks.json + qa_guard.py -> {dest_agents_dir}")
            if not args.dry_run:
                dest_guard.parent.mkdir(parents=True, exist_ok=True)
                hooks_text = (QA_ROOT / "hooks.json").read_text(encoding="utf-8")
                if os.name == "nt":
                    hooks_text = hooks_text.replace("python3 ./hooks/qa_guard.py", "python ./hooks/qa_guard.py")
                dest_hooks_json.write_text(hooks_text, encoding="utf-8")
                shutil.copy2(QA_ROOT / "hooks" / "qa_guard.py", dest_guard)

    # 6. Project discovery, tailored project MCP server, and AI hydration
    if auto_mode and discovery_report is not None and not args.dry_run:
        if args.hydrate:
            hyd_res = run_ai_hydration(
                target_abs,
                discovery_report,
                QA_ROOT,
                cli=args.cli,
                ai_cmd=args.ai_cmd,
            )
            print(f"[hydrate] status={hyd_res['status']} project_mcp={hyd_res['artifacts']['project_mcp']}")
        else:
            paths = write_hydration_scaffolding(target_abs, discovery_report, QA_ROOT)
            print(f"[scaffold] discovery={paths['discovery']} project_mcp={paths['project_mcp']}")

    # 7. Optional Playwright native Test Agents initialization
    if args.playwright_agents:
        dest_rules = target_abs / ".agents" / "playwright-healer-rules.md"
        _copy_or_symlink(
            QA_ROOT / "agents" / "playwright-healer-rules.md",
            dest_rules,
            is_dir=False,
            force=args.force,
            dry_run=args.dry_run,
        )
        npx_bin = shutil.which("npx")
        if npx_bin and not args.dry_run:
            print(f"[run] npx --yes playwright init-agents --loop={args.playwright_agents}")
            subprocess.run(
                [npx_bin, "--yes", "playwright", "init-agents", f"--loop={args.playwright_agents}"],
                cwd=str(target_abs),
                check=False,
            )

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cross-platform installer for reusable QA skills, packs, templates, hooks, and MCP configs."
    )
    parser.add_argument("--list", action="store_true", help="List skills, packs, templates, and MCP presets")
    parser.add_argument("--auto", action="store_true", help="Auto-detect target repo stack, install setup & project MCP")
    parser.add_argument("--hydrate", action="store_true", help="Run --auto plus AI codebase hydration & skill synthesis")
    parser.add_argument(
        "--cli",
        default="auto",
        choices=["auto", "claude", "codex", "gemini", "copilot", "prompt-only"],
        help="AI CLI for --hydrate (default: auto)",
    )
    parser.add_argument("--ai-cmd", default="", help="Custom AI CLI command for --hydrate")
    parser.add_argument("--doctor", action="store_true", help="Run QA toolkit & workspace hygiene checks")
    parser.add_argument("--pack", action="append", help="Install domain pack(s) from packs/ (repeatable or CSV)")
    parser.add_argument("--skills", default="", help="Comma-separated skill names or 'all'")
    parser.add_argument(
        "--agent",
        default="agents",
        choices=[*AGENT_SKILL_DIRS.keys(), "all"],
        help="Target agent directory or 'all' (default: agents)",
    )
    parser.add_argument("--template", action="append", help="Starter template(s) (repeatable or CSV)")
    parser.add_argument("--mcp", default="", help="MCP preset name (web-qa, api-qa, cli-first)")
    parser.add_argument("--agents-md", action="store_true", help="Install AGENTS.md")
    parser.add_argument("--hooks", action="store_true", help="Install QA Guard hooks.json + qa_guard.py")
    parser.add_argument("--playwright-agents", default="", help="Run playwright init-agents for claude|vscode|codex|opencode")
    parser.add_argument("--symlink", action="store_true", help="Prefer symlinks (falls back to copy on Windows if needed)")
    parser.add_argument("--copy", action="store_true", help="Force copying instead of symlinks")
    parser.add_argument("--force", action="store_true", help="Overwrite existing destination files/folders")
    parser.add_argument("--dry-run", action="store_true", help="Preview planned actions without writing files")
    parser.add_argument("--target", default=".", help="Target repository directory (default: current directory)")
    args = parser.parse_args(argv)
    if args.copy:
        args.symlink = False
    return install(args)


if __name__ == "__main__":
    raise SystemExit(main())
