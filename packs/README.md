# Domain & Stack QA Packs

Domain packs bundle curated combinations of `skills`, `templates`, and `mcp_preset` configs so contributors can share complete vertical/domain setups without modifying core installer code.

## Usage

```bash
python3 bin/install.py --pack healthcare-pii --target /path/to/app
python3 bin/install.py --pack dms-autorepair --target /path/to/dms
```

## Available Packs

* [`web-qa.json`](./web-qa.json) — Web UI E2E testing, flake triage, Playwright starter, and `cli-first` MCP
* [`api-qa.json`](./api-qa.json) — API contract audits, Pytest/Schemathesis starter, and `api-qa` MCP
* [`security-qa.json`](./security-qa.json) — Requirements/PR/API security review skills + QA Guard hooks
* [`release-qa.json`](./release-qa.json) — PR risk review, bug reporting, flaky triage, and k6 smoke starter
* [`healthcare-pii.json`](./healthcare-pii.json) — Healthcare, HIPAA, PII minimization, RBAC/IDOR, and synthetic fixtures
* [`sync-saas.json`](./sync-saas.json) — Event-driven sync SaaS, webhook idempotency, conflict resolution, and DLQ recovery
* [`insurance-desktop-web.json`](./insurance-desktop-web.json) — Hybrid Desktop (WPF/WinUI/Electron) + Web portal parity and locking
* [`dms-autorepair.json`](./dms-autorepair.json) — Auto-repair DMS full customer/RO/VIN/parts lifecycle
* [`ecommerce-magento.json`](./ecommerce-magento.json) — Magento 2 storefront, GraphQL/`webapi.xml`, inventory & checkout webhooks
* [`booking-spa.json`](./booking-spa.json) — Angular/React ticket booking, seat-lock races, hold TTLs & venue timezones
