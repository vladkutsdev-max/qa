# QA Guard Lifecycle Hooks

Deterministic guardrails that execute outside the model's reasoning loop via [`hooks.json`](../hooks.json) and [`qa_guard.py`](./qa_guard.py).

## Enforced Controls

1. **`PreToolUse` Secret & Hygiene Gate:**
   - Blocks `git add` on unsanitized `.har` files, `.env` files, `.trace.zip` bundles, and private keys.
   - Blocks `git push --force` to `main`/`master` and destructive `DROP TABLE` / `TRUNCATE TABLE` commands.
   - Blocks writing hardcoded private keys, AWS/GitHub/Stripe live keys, or `.env`/raw `.har` files via file-edit tools.

2. **`Stop` Test Anti-Pattern Gate:**
   - Scans modified/untracked test files (`*.spec.*`, `*.test.*`, `test_*.py`) in the workspace before the agent finishes.
   - Flags `waitForTimeout` / `time.sleep`, `.only()`, deep XPath selectors, and `test.skip` without a linked ticket reference, asking the agent to fix them before wrapping up.

## Installing Into Any Project

```bash
~/qa/bin/install.sh --hooks --target /path/to/your-app
```

This copies `hooks.json` and `hooks/qa_guard.py` into `<target>/.agents/`.
