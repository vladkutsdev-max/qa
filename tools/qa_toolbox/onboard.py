"""Universal codebase analyzer and QA onboarding generator (zero-placeholder context + custom skill/rule synthesis)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .bootstrap import detect_project_profile
from .contract_diff import parse_openapi_text
from .models import get_validation_backend, validate_contract

_SKIP_DIRS = frozenset(
    {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next", "vendor", ".qa-cache"}
)
_CODE_EXTS = frozenset({".py", ".ts", ".tsx", ".js", ".jsx", ".php", ".cs", ".java", ".go", ".sql", ".xml", ".prisma"})

_PY_ROUTE_RE = re.compile(r"@(?:app|router|bp|blueprint)\.(get|post|put|patch|delete|route)\(\s*['\"]([^'\"]+)['\"]")
_JS_ROUTE_RE = re.compile(r"(?:app|router)\.(get|post|put|patch|delete)\(\s*['\"]([^'\"]+)['\"]")
_NEST_ROUTE_RE = re.compile(r"@(Get|Post|Put|Patch|Delete)\(\s*(?:['\"]([^'\"]*)['\"])?\s*\)")
_MAGENTO_ROUTE_RE = re.compile(r"<route\s+id=['\"]([^'\"]+)['\"]\s+frontName=['\"]([^'\"]+)['\"]")
_SQL_TABLE_RE = re.compile(r"CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?\s+[`'\"]?([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE)
_PY_MODEL_RE = re.compile(r"^class\s+([A-Z][A-Za-z0-9_]*)\((?:Base|Model|BaseModel|SQLModel|db\.Model)[^)]*\):", re.MULTILINE)
_PRISMA_MODEL_RE = re.compile(r"^model\s+([A-Z][A-Za-z0-9_]*)\s*\{", re.MULTILINE)
_TS_ENTITY_RE = re.compile(r"^(?:export\s+)?(?:interface|class)\s+([A-Z][A-Za-z0-9_]*(?:Entity|Model|DTO|Schema|Order|User|Patient|Claim|Policy|Booking|Vehicle))\b", re.MULTILINE)
_AUTH_HINT_RE = re.compile(r"(auth|jwt|oauth|rbac|permission|guard|middleware|session)", re.IGNORECASE)

_DOMAIN_PROFILES: dict[str, dict[str, Any]] = {
    "healthcare-pii-qa": {
        "keywords": ("patient", "hipaa", "fhir", "clinical", "medical", "phi", "diagnosis", "telehealth", "prescription"),
        "skill_title": "Healthcare & PII QA Audit",
        "focus": [
            "Verify PHI/PII isolation across API responses, logs, and HAR captures (`har-sanitizer` mandatory).",
            "Enforce tenant/provider IDOR checks (`401` vs `403` vs `404`) on patient & clinical record routes.",
            "Validate synthetic test fixtures never use real patient SSNs, DOBs, or phone numbers (`audit_synthetic_payload`).",
        ],
        "rule": {
            "id": "healthcare_phi_surface",
            "tag": "healthcare_pii",
            "severity": "CRITICAL",
            "enforcement": "advisory",
            "scope": "added_line",
            "pattern": r"\b(?:ssn|dob|medical_record|patient_id|phi|hipaa)\b",
            "message": "PHI/PII healthcare identifier touched in diff; verify sanitization and 403 tenant isolation tests.",
        },
    },
    "magento-commerce-qa": {
        "keywords": ("magento", "adobe_commerce", "registration.php", "db_schema.xml", "quote", "sales_order"),
        "skill_title": "Magento & E-Commerce QA",
        "focus": [
            "Audit custom modules (`app/code/*`), `etc/webapi.xml`, and `db_schema.xml` ACL & price-calculation paths.",
            "Verify cart/checkout tax rounding, coupon stacking, idempotent order placement, and concurrency stock locks.",
            "Validate REST/GraphQL storefront endpoints for BOLA on customer quotes & order history.",
        ],
        "rule": {
            "id": "magento_checkout_module",
            "tag": "payments_billing",
            "severity": "HIGH",
            "enforcement": "advisory",
            "scope": "path",
            "pattern": r"(?:app/code/|etc/webapi\.xml|db_schema\.xml)",
            "message": "Magento module/WebAPI/schema modified; verify ACL resources and checkout/pricing regression suite.",
        },
    },
    "booking-frontend-qa": {
        "keywords": ("@angular/core", "fullcalendar", "booking", "reservation", "appointment", "timeslot", "slot"),
        "skill_title": "Booking & SPA Workflow QA",
        "focus": [
            "Verify concurrent slot booking idempotency (double-submit / race on final seat or appointment window).",
            "Test timezone & DST boundary transitions (UTC storage vs local calendar display) and accessible keyboard dates.",
            "Use role/label locators and intercept real booking API responses rather than fixed delays.",
        ],
        "rule": {
            "id": "booking_slot_race",
            "tag": "concurrency",
            "severity": "HIGH",
            "enforcement": "advisory",
            "scope": "added_line",
            "pattern": r"\b(?:timeslot|reservation|booking|appointment)\b",
            "message": "Booking/timeslot logic changed; verify concurrency conflict handling and timezone boundaries.",
        },
    },
    "automotive-dms-qa": {
        "keywords": ("vin", "repair_order", "dms", "workorder", "technician", "service_bay", "estimate"),
        "skill_title": "Automotive DMS Lifecycle QA",
        "focus": [
            "Verify full state machine: Customer Arrival -> Inspection -> Estimate Approval -> Parts Allocation -> Invoice -> Payment.",
            "Check VIN validation boundaries, labor/parts tax rounding with Decimal, and role permissions (advisor vs tech).",
            "Confirm repair order totals reconcile directly against persisted DB line items.",
        ],
        "rule": {
            "id": "dms_workorder_state",
            "tag": "payments_billing",
            "severity": "HIGH",
            "enforcement": "advisory",
            "scope": "added_line",
            "pattern": r"\b(?:repair_order|work_order|vin|invoice_total|estimate)\b",
            "message": "DMS work-order/VIN/estimate logic changed; verify state transition & DB billing reconciliation tests.",
        },
    },
    "insurance-platform-qa": {
        "keywords": ("policy", "claim", "underwriting", ".csproj", "wpf", "winui", "premium", "deductible"),
        "skill_title": "Insurance Web & Desktop QA",
        "focus": [
            "Test premium/deductible rounding boundaries, policy effective-date cutoffs, and duplicate claim submission prevention.",
            "Separate deterministic API/calculation domain rules from UI portal & desktop client automation wrappers.",
            "Audit multi-tenant broker vs policyholder authorization boundaries across portals and services.",
        ],
        "rule": {
            "id": "insurance_claim_rule",
            "tag": "payments_billing",
            "severity": "HIGH",
            "enforcement": "advisory",
            "scope": "added_line",
            "pattern": r"\b(?:claim_id|policy_number|premium|deductible|underwrite)\b",
            "message": "Insurance underwriting/claim calculation modified; verify boundary tables & duplicate claim guards.",
        },
    },
}


def _iter_repo_files(root: Path, max_files: int = 1200) -> list[Path]:
    collected: list[Path] = []
    for cur_root, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS and not d.startswith("."))
        for fname in sorted(filenames):
            collected.append(Path(cur_root) / fname)
            if len(collected) >= max_files:
                return collected
    return collected


def analyze_repository_context(target_dir: str | Path) -> dict[str, Any]:
    """Deep-scan target repository to extract real endpoints, models, test commands, OpenAPI specs, and domain risks."""
    root = Path(target_dir).resolve()
    base_profile = detect_project_profile(root)
    files = _iter_repo_files(root)

    endpoints: list[dict[str, str]] = []
    seen_ep: set[tuple[str, str]] = set()
    models: list[str] = []
    auth_files: list[str] = []
    env_keys: list[str] = []
    openapi_specs: list[str] = []
    test_commands: list[str] = []
    corpus_samples: list[str] = [(base_profile.get("signals") and " ".join(base_profile["signals"])) or ""]

    pkg_json = root / "package.json"
    if pkg_json.is_file():
        try:
            pdata = json.loads(pkg_json.read_text(encoding="utf-8"))
            scripts = pdata.get("scripts") or {}
            corpus_samples.append(json.dumps(pdata.get("dependencies") or {}))
            for k in ("test", "test:e2e", "e2e", "lint", "typecheck"):
                if k in scripts:
                    cmd = "npm test" if k == "test" else f"npm run {k}"
                    if cmd not in test_commands:
                        test_commands.append(cmd)
        except json.JSONDecodeError:
            pass

    if (root / "pyproject.toml").is_file() or (root / "pytest.ini").is_file():
        test_commands.append("pytest -v")
    if (root / "composer.json").is_file():
        test_commands.append("vendor/bin/phpunit")
    if any(root.glob("*.sln")) or any(root.glob("*.csproj")):
        test_commands.append("dotnet test")
    if (root / "go.mod").is_file():
        test_commands.append("go test ./...")

    for env_name in (".env.example", ".env.template", ".env.sample"):
        epath = root / env_name
        if epath.is_file():
            for line in epath.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = line.strip()
                if s and not s.startswith("#") and "=" in s:
                    key = s.split("=", 1)[0].strip()
                    if key and key not in env_keys:
                        env_keys.append(key)

    for path in files:
        rel = path.relative_to(root).as_posix()
        low = rel.lower()

        if any(tok in low for tok in ("openapi", "swagger")) and low.endswith((".json", ".yaml", ".yml")):
            openapi_specs.append(rel)
            try:
                spec_obj = parse_openapi_text(path.read_text(encoding="utf-8", errors="ignore"))
                for op_path, item in (spec_obj.get("paths") or {}).items():
                    if isinstance(item, dict):
                        for meth in item:
                            if meth.lower() in {"get", "post", "put", "patch", "delete"}:
                                key = (meth.upper(), op_path)
                                if key not in seen_ep:
                                    seen_ep.add(key)
                                    endpoints.append({"method": meth.upper(), "path": op_path, "source_file": rel})
            except Exception:
                pass
            continue

        if path.suffix.lower() not in _CODE_EXTS:
            continue

        try:
            text = path.read_text(encoding="utf-8", errors="ignore")[:80000]
        except OSError:
            continue

        corpus_samples.append(low + " " + text[:4000])
        if _AUTH_HINT_RE.search(low) and len(auth_files) < 25:
            auth_files.append(rel)

        if path.suffix == ".py":
            for m in _PY_ROUTE_RE.finditer(text):
                k = (m.group(1).upper(), m.group(2))
                if k not in seen_ep:
                    seen_ep.add(k)
                    endpoints.append({"method": k[0], "path": k[1], "source_file": rel})
            for m in _PY_MODEL_RE.finditer(text):
                if m.group(1) not in models:
                    models.append(m.group(1))
        elif path.suffix in {".ts", ".tsx", ".js", ".jsx"}:
            for m in _JS_ROUTE_RE.finditer(text):
                k = (m.group(1).upper(), m.group(2))
                if k not in seen_ep:
                    seen_ep.add(k)
                    endpoints.append({"method": k[0], "path": k[1], "source_file": rel})
            for m in _NEST_ROUTE_RE.finditer(text):
                sub = "/" + (m.group(2) or "").lstrip("/")
                k = (m.group(1).upper(), sub)
                if k not in seen_ep:
                    seen_ep.add(k)
                    endpoints.append({"method": k[0], "path": k[1], "source_file": rel})
            for m in _TS_ENTITY_RE.finditer(text):
                if m.group(1) not in models:
                    models.append(m.group(1))
        elif path.suffix == ".xml" and "routes" in low:
            for m in _MAGENTO_ROUTE_RE.finditer(text):
                k = ("ANY", f"/{m.group(2).lstrip('/')}")
                if k not in seen_ep:
                    seen_ep.add(k)
                    endpoints.append({"method": "ANY", "path": k[1], "source_file": rel})

        if path.suffix in {".sql", ".prisma"} or "migration" in low:
            for m in _SQL_TABLE_RE.finditer(text):
                if m.group(1) not in models:
                    models.append(m.group(1))
            for m in _PRISMA_MODEL_RE.finditer(text):
                if m.group(1) not in models:
                    models.append(m.group(1))

    corpus_lower = "\n".join(corpus_samples).lower()
    detected_domains: list[str] = []
    for dkey, dmeta in _DOMAIN_PROFILES.items():
        if any(kw in corpus_lower for kw in dmeta["keywords"]):
            detected_domains.append(dkey)

    domain_packs = list(dict.fromkeys([*base_profile["recommended_skills"]]))
    mcp_tools = [
        "analyze_git_diff_risk",
        "compare_openapi_contracts",
        "sanitize_har_file",
        "inspect_har_errors",
        "summarize_test_report",
        "track_flaky_tests",
        "generate_edge_case_inputs",
        "check_ai_budget",
    ]

    result: dict[str, Any] = {
        "schema_version": "1.0",
        "target_dir": str(root),
        "validation_backend": get_validation_backend(),
        "detected_stacks": list(base_profile["signals"]),
        "detected_domains": detected_domains,
        "domain_packs": domain_packs,
        "recommended_mcp_preset": base_profile["recommended_mcp_preset"],
        "extracted_endpoints": endpoints[:50],
        "extracted_models": sorted(models)[:50],
        "auth_surfaces": auth_files[:20],
        "env_var_keys": env_keys[:30],
        "test_commands": test_commands or ["python3 -m pytest"],
        "openapi_specs": sorted(set(openapi_specs))[:20],
        "mcp_tools": mcp_tools,
        "generated_skills": [],
    }
    return validate_contract("project_context", result)


def _render_qa_context_markdown(ctx: dict[str, Any]) -> str:
    lines = [
        "# Repository QA Context (Generated by qa-onboard)",
        "",
        f"- **Target:** `{ctx['target_dir']}`",
        f"- **Detected Stacks:** {', '.join(f'`{s}`' for s in ctx['detected_stacks']) or '`generic`'}",
        f"- **Detected Domains:** {', '.join(f'`{d}`' for d in ctx.get('detected_domains') or []) or '`core-web-api`'}",
        f"- **Recommended MCP Preset:** `{ctx['recommended_mcp_preset']}`",
        "",
        "## Test Commands",
        "",
        *(f"- `{cmd}`" for cmd in ctx["test_commands"]),
        "",
    ]
    if ctx["extracted_endpoints"]:
        lines.extend(["## Extracted API Endpoints", ""])
        for ep in ctx["extracted_endpoints"][:15]:
            lines.append(f"- `{ep['method']} {ep['path']}` (`{ep['source_file']}`)")
        lines.append("")
    if ctx["extracted_models"]:
        lines.extend(["## Extracted Data Models / Tables", "", f"- {', '.join(f'`{m}`' for m in ctx['extracted_models'][:15])}", ""])
    if ctx.get("auth_surfaces"):
        lines.extend(["## Auth & Security Surfaces", "", *(f"- `{a}`" for a in ctx["auth_surfaces"][:10]), ""])
    if ctx.get("env_var_keys"):
        lines.extend(["## Required Test Env Keys (.env.example)", "", f"- {', '.join(f'`{k}`' for k in ctx['env_var_keys'][:15])}", ""])
    if ctx["openapi_specs"]:
        lines.extend(["## OpenAPI Specs", "", *(f"- `{s}`" for s in ctx["openapi_specs"]), ""])
    return "\n".join(lines).rstrip() + "\n"


def onboard_repository(
    target_dir: str | Path,
    *,
    write_artifacts: bool = False,
    generate_missing_skills: bool = False,
) -> dict[str, Any]:
    """Analyze a target repo and optionally synthesize grounded QA context, domain skills, rules, and MCP config."""
    root = Path(target_dir).resolve()
    ctx = analyze_repository_context(root)
    written_files: list[str] = []
    generated_skills: list[str] = []

    if write_artifacts:
        agents_dir = root / ".agents"
        agents_dir.mkdir(parents=True, exist_ok=True)

        if generate_missing_skills:
            rules_to_write: list[dict[str, Any]] = []
            skills_root = agents_dir / "skills"
            for domain_slug in ctx.get("detected_domains") or []:
                meta = _DOMAIN_PROFILES[domain_slug]
                sdir = skills_root / domain_slug
                sdir.mkdir(parents=True, exist_ok=True)
                bullets = "\n".join(f"- {item}" for item in meta["focus"])
                ep_hint = (
                    ", ".join(f"`{e['method']} {e['path']}`" for e in ctx["extracted_endpoints"][:5])
                    or "repository routes"
                )
                skill_md = (
                    "---\n"
                    f"name: {domain_slug}\n"
                    f"description: >-\n"
                    f"  Domain-specific QA checklist generated for {root.name} ({meta['skill_title']}).\n"
                    f"  Applies to {', '.join(ctx['detected_stacks']) or 'application'} workflows and routes.\n"
                    "license: MIT\n"
                    "metadata:\n"
                    "  author: qa-onboard\n"
                    '  version: "1.0.0"\n'
                    "---\n\n"
                    f"# {meta['skill_title']}\n\n"
                    f"Tailored QA rules synthesized for `{root.name}` covering {ep_hint}.\n\n"
                    "## Critical Checks\n\n"
                    f"{bullets}\n"
                )
                skill_path = sdir / "SKILL.md"
                skill_path.write_text(skill_md, encoding="utf-8")
                written_files.append(str(skill_path))
                generated_skills.append(domain_slug)
                rules_to_write.append(meta["rule"])

            if rules_to_write:
                rules_dir = agents_dir / "qa-rules"
                rules_dir.mkdir(parents=True, exist_ok=True)
                rfile = rules_dir / "generated-domain-rules.json"
                rfile.write_text(json.dumps({"rules": rules_to_write}, indent=2) + "\n", encoding="utf-8")
                written_files.append(str(rfile))

        ctx["generated_skills"] = generated_skills
        ctx = validate_contract("project_context", ctx)

        ctx_json = agents_dir / "project-context.json"
        ctx_json.write_text(json.dumps(ctx, indent=2) + "\n", encoding="utf-8")
        written_files.append(str(ctx_json))

        ctx_md = agents_dir / "qa-context.md"
        ctx_md.write_text(_render_qa_context_markdown(ctx), encoding="utf-8")
        written_files.append(str(ctx_md))

    return {
        "context": ctx,
        "written_files": written_files,
        "generated_skills": generated_skills,
    }
