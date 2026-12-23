# Security, Threat Model & Data-Handling Guarantees

Teams adopt QA toolkits inside CI pipelines and engineering workstations where tokens, cookies, and untrusted PR inputs interact. This repository documents explicit defense-in-depth safeguards alongside their **architectural limits**.

## 1. Zero Persistence & Zero Telemetry

- **No External Servers:** Every CLI in [`tools/`](tools), [`hooks/qa_guard.py`](hooks/qa_guard.py), and [`mcp/servers/qa-toolbox-mcp/server.py`](mcp/servers/qa-toolbox-mcp/server.py) executes locally on standard Python 3.11+ with **zero** network telemetry or external data storage.
- **Read-Only Verification Default:** Database verification templates require read-only credentials against local or staging datasets only.

## 2. HAR Capture Redaction (`tools/har-sanitizer`)

Before a browser `.har` trace leaves a workstation or enters an LLM prompt, [`tools/qa_toolbox/har.py`](tools/qa_toolbox/har.py) deterministically redacts:
- Auth headers & cookies (`Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `X-Api-Key`)
- Embedded JWTs (`eyJ...`) and Bearer tokens across URLs, headers, and bodies
- Sensitive query-string parameters and JSON body fields (`password`, `token`, `secret`, `ssn`, `credit_card`, plus caller-supplied keys)
- Unmodified `.har` inputs remain untouched; sanitized output writes explicitly to `*.sanitized.har`.

## 3. Lifecycle Guardrails (`hooks/qa_guard.py`)

Evaluated by unit and adversarial tests ([`tests/test_qa_guard.py`](tests/test_qa_guard.py)):
- Blocks force-pushes targeting `main`/`master` regardless of flag ordering (`--force`, `-f`, `+main`, bare push on `main`).
- Blocks direct edits and bulk `git add` staging (`.`, `-A`, `-u`, `*`) when `.env`, unsanitized `.har`, `.pem`, `.key`, or SSH keys exist.
- Blocks destructive SQL (`DROP TABLE`, `TRUNCATE TABLE`), dangerous recursive deletes (`rm -rf /`, `~`, `.`), piped shell downloads (`curl ... | bash`), and shell exfiltration of `.env`/keys.
- Flags hardcoded key patterns and embedded prompt-injection overrides in untrusted diff/bug-note arguments (`UserPromptSubmit`, `DiffReview`, `PreToolUse`).

## 4. Threat Model, Known Limitations & Enterprise Controls

> [!IMPORTANT]
> **Regex and CLI argument inspection (`qa_guard.py`) are developer workflow guardrails, NOT an OS security boundary.**

| Threat Vector | Guardrail Coverage | Known Bypass / Architectural Limit | Required Enterprise Mitigation |
| :--- | :--- | :--- | :--- |
| **Untrusted PR Diffs / Issues (Indirect Prompt Injection)** | `scan_prompt_injection()` rejects common override directives passed to analysis tools | Semantic paraphrasing, multi-turn split payloads, or non-English directives can evade regex patterns | Treat all PR diffs, Jira tickets, and HAR payloads as untrusted data; disable autonomous shell execution during read-only triage |
| **Arbitrary Command Obfuscation** | `shlex.split` detects chained `rm -rf`, `curl \| bash`, and `.env` paths | Interpreters (`python3 -c`, `base64 -d \| sh`, symlinks, variables like `F=.env; cat $F`) can bypass static command inspection | Run AI-generated tests/commands inside ephemeral rootless containers ([`Dockerfile`](Dockerfile)) with scoped read-only mounts and network egress allowlists |
| **MCP Privilege Escalation** | `qa-toolbox-mcp` exposes deterministic local QA tools (default [`cli-first.mcp.json`](mcp/presets/cli-first.mcp.json)) | Attaching writable GitHub/Postgres MCPs with admin tokens expands blast radius | Enforce least-privilege read-only DB users, fine-grained GitHub PR-comment tokens, and mandatory human approval on PR merges (`protect-main`) |
| **Silent Test Weakening by AI Healers** | `Stop` hook blocks `waitForTimeout`, `.only()`, brittle XPath, untracked skips | An AI could rewrite a strict assertion to a weaker one if unconstrained | Enforce human review gate on `tests/`, [`agents/playwright-healer-rules.md`](agents/playwright-healer-rules.md), and CI mutation checks ([`examples/mutation-check/`](examples/mutation-check/README.md)) |

## 5. Reporting a Vulnerability

Open a **GitHub Security Advisory** (`Security` tab -> `Report a vulnerability`) with synthetic reproduction payloads only—never attach real credentials, session tokens, or customer records.
