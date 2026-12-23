"""Deep multi-domain codebase scanner producing a Pydantic ProjectDiscoveryReport."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .schemas import ProjectDiscoveryReport
from .telemetry import start_qa_span

_SKIP_DIRS = frozenset(
    {
        ".git",
        "node_modules",
        "vendor",
        ".venv",
        "venv",
        "dist",
        "build",
        "out",
        "target",
        "bin",
        "obj",
        "__pycache__",
        ".next",
        ".angular",
        "coverage",
        "playwright-report",
        "test-results",
    }
)

_EXT_LANG = {
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".py": "python",
    ".php": "php",
    ".phtml": "php",
    ".cs": "csharp",
    ".java": "java",
    ".kt": "kotlin",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
}

_DOMAIN_SIGNALS: dict[str, tuple[str, ...]] = {
    "healthcare-pii": (
        "patient",
        "hipaa",
        "fhir",
        "hl7",
        "icd10",
        "medical_record",
        "mrn",
        "phi",
        "diagnosis",
        "prescription",
        "ehr",
    ),
    "sync-saas": (
        "sync_engine",
        "idempotency",
        "outbox",
        "reconcile",
        "conflict_resolution",
        "crdt",
        "webhook",
        "delta_sync",
        "checkpoint",
        "dead_letter",
    ),
    "insurance-desktop-web": (
        "policy",
        "claim",
        "underwriting",
        "premium",
        "coverage",
        "endorsement",
        "beneficiary",
        "adjuster",
        "deductible",
    ),
    "dms-autorepair": (
        "repair_order",
        "work_order",
        "service_bay",
        "technician",
        "parts_inventory",
        "dealership",
        "vin",
        "mileage",
        "estimate",
        "inspection",
    ),
    "ecommerce-magento": (
        "magento",
        "checkout",
        "quote",
        "cart",
        "catalog",
        "sku",
        "shipping",
        "coupon",
        "inventory",
    ),
    "booking-spa": (
        "booking",
        "reservation",
        "seat_map",
        "seat_lock",
        "ticket",
        "showtime",
        "hold_expiry",
        "availability",
        "itinerary",
    ),
}

_PII_KEYWORDS = ("ssn", "dob", "date_of_birth", "passport", "credit_card", "tax_id", "mrn", "phi", "hipaa")

_ROUTE_RE = re.compile(
    r"""(?:url=["']([^"']+)["']|path:\s*['"]([^'"]+)['"]|@(?:app|router)\.(?:get|post|put|patch|delete)\(\s*['"]([^'"]+)['"]|\.(?:get|post|put|patch|delete)\(\s*['"](/[^'"]+)['"])"""
)
_ENTITY_RE = re.compile(r"\b(?:class|interface|model|table|type)\s+([A-Z][A-Za-z0-9_]{2,40})\b")


def _iter_repo_files(root: Path, max_files: int = 2500) -> list[Path]:
    collected: list[Path] = []
    stack = [root]
    while stack and len(collected) < max_files:
        cur = stack.pop()
        try:
            entries = sorted(cur.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for entry in entries:
            if entry.is_dir():
                if entry.name not in _SKIP_DIRS and not entry.name.startswith(".agents"):
                    stack.append(entry)
            elif entry.is_file():
                collected.append(entry)
                if len(collected) >= max_files:
                    break
    return collected


def discover_project(target_dir: str | Path, qa_root: str | Path | None = None) -> ProjectDiscoveryReport:
    """Deeply inspect target_dir for stack, domain verticals, routes, entities, and uncovered skills."""
    root = Path(target_dir).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Target directory not found: {root}")

    with start_qa_span("qa.scanner.discover", attributes={"qa.target_dir": str(root)}):
        files = _iter_repo_files(root)

        languages: set[str] = set()
        frameworks: set[str] = set()
        test_runners: set[str] = set()
        api_protocols: set[str] = set()
        app_surfaces: set[str] = set()
        entities: set[str] = set()
        routes: set[str] = set()
        test_commands: list[str] = []
        compliance_signals: set[str] = set()

        domain_hits: dict[str, int] = {k: 0 for k in _DOMAIN_SIGNALS}

        # Manifest-level checks
        pkg_path = root / "package.json"
        pkg_deps: dict[str, str] = {}
        if pkg_path.is_file():
            try:
                pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
                pkg_deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
                scripts = pkg.get("scripts") or {}
                for sname in ("test", "test:e2e", "test:smoke", "e2e"):
                    if sname in scripts:
                        test_commands.append(f"npm run {sname}" if sname != "test" else "npm test")
            except json.JSONDecodeError:
                pass

        if "@angular/core" in pkg_deps or (root / "angular.json").is_file():
            frameworks.add("angular")
            app_surfaces.add("web-spa")
        if any(k in pkg_deps for k in ("react", "next", "vite", "vue", "svelte")):
            for fw in ("react", "next", "vite", "vue", "svelte"):
                if fw in pkg_deps:
                    frameworks.add(fw)
            app_surfaces.add("web-spa")
        if "electron" in pkg_deps:
            frameworks.add("electron")
            app_surfaces.add("desktop")
        if "@playwright/test" in pkg_deps or any(
            (root / c).is_file() for c in ("playwright.config.ts", "playwright.config.js", "playwright.config.mjs")
        ):
            test_runners.add("playwright")
        if "cypress" in pkg_deps:
            test_runners.add("cypress")
        if any(k in pkg_deps for k in ("jest", "vitest")):
            test_runners.add("jest" if "jest" in pkg_deps else "vitest")
        if any(k in pkg_deps for k in ("express", "fastify", "@nestjs/core", "hono")):
            for fw in ("express", "fastify", "@nestjs/core", "hono"):
                if fw in pkg_deps:
                    frameworks.add(fw.lstrip("@").replace("/", "-"))
            app_surfaces.add("backend-api")
        if any(k in pkg_deps for k in ("socket.io", "ws")):
            api_protocols.add("websocket")
        if "react-native" in pkg_deps or "expo" in pkg_deps:
            frameworks.add("react-native")
            app_surfaces.add("mobile")

        composer_path = root / "composer.json"
        if composer_path.is_file():
            languages.add("php")
            text_lower = composer_path.read_text(encoding="utf-8", errors="ignore").lower()
            if "magento/" in text_lower:
                frameworks.add("magento2")
                app_surfaces.update({"web-storefront", "backend-api"})
                domain_hits["ecommerce-magento"] += 5
            if "laravel/framework" in text_lower:
                frameworks.add("laravel")
                app_surfaces.add("backend-api")
            if "phpunit/phpunit" in text_lower:
                test_runners.add("phpunit")
                test_commands.append("vendor/bin/phpunit")

        pyproject_path = root / "pyproject.toml"
        if pyproject_path.is_file() or (root / "requirements.txt").is_file():
            languages.add("python")
            py_text = ""
            if pyproject_path.is_file():
                py_text += pyproject_path.read_text(encoding="utf-8", errors="ignore").lower()
            if (root / "requirements.txt").is_file():
                py_text += (root / "requirements.txt").read_text(encoding="utf-8", errors="ignore").lower()
            for fw in ("fastapi", "django", "flask"):
                if fw in py_text:
                    frameworks.add(fw)
                    app_surfaces.add("backend-api")
            if "pytest" in py_text or (root / "pytest.ini").is_file():
                test_runners.add("pytest")
                test_commands.append("pytest")
            if any(q in py_text for q in ("celery", "kafka", "pika", "temporal")):
                frameworks.add("async-workers")
                domain_hits["sync-saas"] += 2

        # File-tree inspection
        for fpath in files:
            ext = fpath.suffix.lower()
            if ext in _EXT_LANG:
                languages.add(_EXT_LANG[ext])

            rel_lower = str(fpath.relative_to(root)).lower()
            name_lower = fpath.name.lower()

            if ext in {".csproj", ".sln"} or name_lower == "app.xaml":
                languages.add("csharp")
                content = fpath.read_text(encoding="utf-8", errors="ignore")
                if any(k in content for k in ("UseWPF", "UseWindowsForms", "WinUI", "Maui", "FlaUI")):
                    frameworks.add("dotnet-desktop")
                    app_surfaces.add("desktop")
                if "dotnet test" not in test_commands:
                    test_commands.append("dotnet test")
                if "flaui" in content.lower() or "winappdriver" in content.lower():
                    test_runners.add("desktop-ui-automation")

            if name_lower == "tauri.conf.json":
                frameworks.add("tauri")
                app_surfaces.add("desktop")
            if "webapi.xml" in name_lower or ("etc" in rel_lower and "module.xml" in name_lower):
                frameworks.add("magento2")
                app_surfaces.update({"web-storefront", "backend-api"})
                domain_hits["ecommerce-magento"] += 4
            if "openapi" in name_lower or "swagger" in name_lower:
                api_protocols.add("openapi")
                app_surfaces.add("backend-api")
            if ext in {".graphql", ".gql"} or name_lower == "schema.graphqls":
                api_protocols.add("graphql")
            if ext == ".proto":
                api_protocols.add("grpc")
            if "k6" in rel_lower and ext == ".js":
                test_runners.add("k6")
            if "pom.xml" == name_lower or "build.gradle" in name_lower:
                languages.add("java")
                app_surfaces.add("backend-api")
                test_runners.add("junit")
            if "pubspec.yaml" == name_lower:
                frameworks.add("flutter")
                app_surfaces.add("mobile")

            # Check path tokens against domain verticals
            for domain, keywords in _DOMAIN_SIGNALS.items():
                for kw in keywords:
                    if kw in rel_lower:
                        domain_hits[domain] += 2

            # Lightweight content scan on small text files for entities, routes, and domain signals
            if ext in {".ts", ".tsx", ".js", ".py", ".php", ".cs", ".java", ".go", ".sql", ".prisma", ".xml", ".yaml", ".yml", ".json", ".graphql"}:
                try:
                    if fpath.stat().st_size <= 131_072:
                        snippet = fpath.read_text(encoding="utf-8", errors="ignore")
                        lowered = snippet.lower()
                        for domain, keywords in _DOMAIN_SIGNALS.items():
                            for kw in keywords:
                                if kw in lowered:
                                    domain_hits[domain] += 1
                        for pii in _PII_KEYWORDS:
                            if pii in lowered:
                                compliance_signals.add(f"pii:{pii}")
                        if len(routes) < 30:
                            for m in _ROUTE_RE.finditer(snippet):
                                val = next((g for g in m.groups() if g), "")
                                if val and len(val) <= 100:
                                    routes.add(val)
                        if len(entities) < 30:
                            for m in _ENTITY_RE.finditer(snippet):
                                entities.add(m.group(1))
                except OSError:
                    pass

        if domain_hits["healthcare-pii"] >= 3 or compliance_signals:
            compliance_signals.add("pii-data-protection")

        # Determine active domain verticals (require score >= 3 so incidental words don't false-trigger)
        domain_verticals = [dom for dom, score in sorted(domain_hits.items()) if score >= 3]
        if "desktop" in app_surfaces and any(s.startswith("web") for s in app_surfaces):
            if "insurance-desktop-web" not in domain_verticals and domain_hits["insurance-desktop-web"] >= 1:
                domain_verticals.append("insurance-desktop-web")

        # Map detected stacks/verticals to packs, skills, templates, MCP preset
        recommended_packs: list[str] = []
        recommended_skills: list[str] = [
            "repo-qa-onboarding",
            "requirements-review",
            "pr-test-review",
            "bug-report-writer",
        ]
        recommended_templates: list[str] = []

        if "healthcare-pii" in domain_verticals:
            recommended_packs.append("healthcare-pii")
            recommended_skills.append("pii-healthcare-qa")
        if "sync-saas" in domain_verticals:
            recommended_packs.append("sync-saas")
            recommended_skills.append("sync-saas-qa")
        if "insurance-desktop-web" in domain_verticals or (
            "desktop" in app_surfaces and any(s.startswith("web") for s in app_surfaces)
        ):
            recommended_packs.append("insurance-desktop-web")
            recommended_skills.append("desktop-web-portal-qa")
        if "dms-autorepair" in domain_verticals:
            recommended_packs.append("dms-autorepair")
            recommended_skills.append("dms-lifecycle-qa")
        if "ecommerce-magento" in domain_verticals or "magento2" in frameworks:
            recommended_packs.append("ecommerce-magento")
            recommended_skills.append("ecommerce-magento-qa")
        if "booking-spa" in domain_verticals:
            recommended_packs.append("booking-spa")
            recommended_skills.append("booking-concurrency-qa")

        if any(s.startswith("web") for s in app_surfaces):
            recommended_skills.extend(["playwright-e2e", "flaky-test-triage"])
            if not any((root / cfg).is_file() for cfg in ("playwright.config.ts", "playwright.config.js", "playwright.config.mjs")):
                recommended_templates.append("playwright-ts")
        if "backend-api" in app_surfaces or api_protocols or "python" in languages:
            recommended_skills.append("api-contract-audit")
            if "python" in languages and not (root / "pyproject.toml").is_file() and not (root / "tests").is_dir():
                recommended_templates.append("api-pytest")
        if not (root / ".github" / "workflows").is_dir():
            recommended_templates.append("github-actions")

        # Identify technologies without dedicated skills in qa/skills/
        known_skill_tech = {
            "playwright",
            "react",
            "next",
            "vite",
            "angular",
            "magento2",
            "dotnet-desktop",
            "electron",
            "openapi",
            "fastapi",
            "django",
            "flask",
            "express",
            "nestjs-core",
            "async-workers",
            "websocket",
        }
        if qa_root:
            existing_skill_names = {
                p.name for p in (Path(qa_root) / "skills").iterdir() if p.is_dir() and not p.name.startswith(".")
            }
        else:
            existing_skill_names = set()

        uncovered: list[str] = []
        for tech in sorted(frameworks | api_protocols):
            if tech not in known_skill_tech and f"{tech}-qa" not in existing_skill_names and tech not in existing_skill_names:
                uncovered.append(tech)

        mcp_preset = "api-qa" if ("backend-api" in app_surfaces and "web-spa" not in app_surfaces and "web-storefront" not in app_surfaces) else (
            "cli-first" if "playwright" in test_runners else ("web-qa" if any(s.startswith("web") for s in app_surfaces) else "cli-first")
        )

        dedup_skills = list(dict.fromkeys(recommended_skills))
        dedup_packs = list(dict.fromkeys(recommended_packs))
        dedup_templates = list(dict.fromkeys(recommended_templates))
        dedup_commands = list(dict.fromkeys(test_commands))

        placeholders = {
            "PRODUCT_SUMMARY": f"{{{{PRODUCT_SUMMARY: Describe core product purpose for {root.name}}}}}",
            "AUTH_FLOW": "{{AUTH_FLOW: Document login/SSO/token/session flow from codebase}}",
            "CRITICAL_ENTITIES": ", ".join(sorted(entities)[:12]) or "{{CRITICAL_ENTITIES: Inspect domain models}}",
            "SAMPLE_ROUTES": ", ".join(sorted(routes)[:12]) or "{{SAMPLE_ROUTES: Inspect API/UI routes}}",
            "TEST_COMMANDS": " | ".join(dedup_commands) or "{{TEST_COMMANDS: Document smoke & regression commands}}",
            "STATE_MACHINES": "{{STATE_MACHINES: Document key entity lifecycle transitions}}",
            "PII_BOUNDARIES": ", ".join(sorted(compliance_signals)) or "{{PII_BOUNDARIES: Confirm PII/compliance scope}}",
        }

        return ProjectDiscoveryReport(
            target_dir=str(root),
            languages=sorted(languages),
            frameworks=sorted(frameworks),
            test_runners=sorted(test_runners),
            api_protocols=sorted(api_protocols),
            app_surfaces=sorted(app_surfaces),
            domain_verticals=dedup_packs or domain_verticals,
            compliance_signals=sorted(compliance_signals),
            detected_entities=sorted(entities)[:25],
            detected_routes=sorted(routes)[:25],
            detected_test_commands=dedup_commands,
            uncovered_technologies=uncovered,
            recommended_packs=dedup_packs,
            recommended_skills=dedup_skills,
            recommended_templates=dedup_templates,
            recommended_mcp_preset=mcp_preset,
            placeholders=placeholders,
        )
