# GitHub Actions QA Workflow Templates

Reusable CI quality gates ready to drop into `.github/workflows/`:

* [`qa-pr-gate.yml`](./qa-pr-gate.yml) — Fast `@smoke` Playwright gate for pull requests, uploading traces on failure.
* [`qa-nightly-regression.yml`](./qa-nightly-regression.yml) — Scheduled sharded full regression run merging blob reports into one HTML report.

Install directly into a project's `.github/workflows/` folder via:

```bash
~/qa/bin/install.sh --template github-actions --target /path/to/your-app
```
