# Assertion-Quality / Mutation Testing Proof (`4/4` Killed)

Automated tests can pass with weak assertions that miss real bugs. This example verifies test-suite strength by starting from a clean passing suite and injecting 4 deliberate regressions into [`pricing.py`](pricing.py).

## Injected Mutations Verified

| ID | Injected Bug | Caught by [`test_pricing.py`](test_pricing.py)? |
| :--- | :--- | :--- |
| `MUT-01` | Bypass RBAC ownership check (`is_owner`) | **Killed (`AssertionError: PermissionError not raised`)** |
| `MUT-02` | Off-by-one zero-item boundary (`<= 0` -> `< 0`) | **Killed (`AssertionError: ValueError not raised`)** |
| `MUT-03` | Relax negative subtotal validation (`< 0` -> `< -100`) | **Killed (`AssertionError: ValueError not raised`)** |
| `MUT-04` | Floor tax cents instead of half-up rounding | **Killed (`239 != 240`)** |

**Result:** `Mutation Score: 4/4 (100% — 0 surviving mutants)`.

## Run Locally

```bash
python3 examples/mutation-check/run_mutations.py
# or via CLI wrapper:
python3 tools/qa-mutation-check
```
