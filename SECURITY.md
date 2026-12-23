# Security & Data-Handling Guarantees

Teams adopt QA toolkits inside CI pipelines and staging workspaces where tokens, cookies, and customer PII can leak into logs or LLM prompts. This repository enforces strict local, deterministic safeguards.

## 1. Zero Persistence & Zero Telemetry

- **No External Servers:** Every CLI in [`tools/`](tools), the hook in [`hooks/qa_guard.py`](hooks/qa_guard.py), and [`mcp/servers/qa-toolbox-mcp/server.py`](mcp/servers/qa-toolbox-mcp/server.py) runs locally on standard Python 3.11+ with **zero** network telemetry or external storage.
- **Read-Only Verification Default:** Database verification templates and playbooks mandate read-only credentials against local or staging datasets only.

## 2. HAR Capture Redaction (`tools/har-sanitizer`)

Before a browser `.har` trace is committed, attached to a bug ticket, or passed into an LLM prompt, [`tools/qa_toolbox/har.py`](tools/qa_toolbox/har.py) deterministically scrubs:

- Auth headers & cookies (`Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `X-Api-Key`)
- Embedded JWTs (`eyJ...`) and Bearer tokens in URLs, headers, and payloads
- Sensitive query-string parameters and JSON body fields (`password`, `token`, `secret`, `ssn`, `credit_card`, plus custom caller keys)
- Any unmodified input `.har` remains isolated; sanitized output writes explicitly to `*.sanitized.har`.

## 3. Lifecycle Guardrails (`hooks/qa_guard.py`)

Evaluated deterministically in CI and tested by [`tests/test_qa_guard.py`](tests/test_qa_guard.py):

- Blocks force-pushes targeting `main` or `master` regardless of flag placement (`--force`, `-f`, `+main`, bare push on `main`).
- Blocks direct writes and bulk `git add` staging (`.`, `-A`, `-u`, `*`) when `.env`, unsanitized `.har`, `.pem`, `.key`, or SSH private keys are present.
- Blocks destructive SQL (`DROP TABLE`, `TRUNCATE TABLE`), dangerous recursive deletes (`rm -rf /`, `~`, `.`), piped remote shell downloads (`curl ... | bash`), and shell exfiltration of `.env`/keys.
- Flags hardcoded secrets (AWS keys, GitHub PATs, Stripe live keys, private key headers) and detects prompt-injection overrides embedded in diffs or untrusted bug notes.

## 4. Reporting a Vulnerability

If you discover a bypass in `qa_guard.py` or a missed redaction rule in `har-sanitizer`, please open a **GitHub Security Advisory** (`Security` tab -> `Report a vulnerability`) or open a minimal issue with reproduction inputs containing synthetic placeholder values only (never real tokens or customer data).
