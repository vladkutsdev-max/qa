# Flaky Test Root-Cause Taxonomy

| Symptom Pattern | Likely Root Cause | Deterministic Fix |
| :--- | :--- | :--- |
| Element found, click has no effect | Hydration / disabled-state race before JS attaches | Assert `toBeEnabled()` or wait for interactive readiness signal |
| Fails only when `--workers > 1` | Shared test user, singleton record, or global DB table | Per-test unique API-seeded entities / isolated worker accounts |
| Timeout at exact midnight or CI timezone | Unpinned `Date.now()` or local-vs-UTC expectation | Pin clock in test or assert relative/UTC-normalized format |
| "Element detached from DOM" during action | List re-rendered during fetch/sort | Wait for network fetch completion before acting on row |
| Passes on fast local machine, fails in CI | CSS animation intercepting click or cold API response | Wait on state change / disable reduced-motion animations in test harness |
| Fails in 1 out of 20 runs with `500` / stale UI | Real race condition in product code | Capture HAR/trace, file product bug, do **not** suppress with retries |
