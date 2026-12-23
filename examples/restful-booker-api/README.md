# Restful-Booker API & Local SQLite Shadow-Ledger Reconciliation

Zero-dependency Python API test suite verifying [`https://restful-booker.herokuapp.com`](https://restful-booker.herokuapp.com) paired with a local SQLite shadow ledger validating relational schema constraints and API-to-SQL reconciliation logic.

> **Scope Note:** Because `restful-booker.herokuapp.com` is an external public sandbox without direct backend database access, the SQLite checks here validate client/ledger state reconciliation and relational invariants (`CHECK (checkout > checkin)`, `CHECK (totalprice >= 0)`) rather than querying Restful-Booker's internal database. For direct API-to-real-application-database integration checks, see [`examples/e2e-workflow/`](../e2e-workflow/README.md).

## Covered Flows (`10` Automated Checks)

- **Health & Auth Token Contract:** `/ping` readiness (`201`) and `/auth` valid token vs invalid credentials (`Bad credentials`).
- **CRUD & Contract Validation:** Schema validation across `POST /booking`, `GET /booking/{id}`, `PUT`, `PATCH`, query filtering, and `DELETE` (`404` post-deletion).
- **Authorization & Negative Boundaries:** Unauthenticated `PUT`/`DELETE` blocked (`403 Forbidden`), incomplete payload rejection (`>= 400`), missing booking (`404`).
- **Local SQLite Shadow-Ledger Reconciliation:** Parameterized SQLite assertions verifying `CREATE` -> `PATCH` -> `DELETE` shadow-ledger consistency and enforcing relational date/price constraints.

## Run Locally

```bash
python3 -m unittest discover -s tests -v
```
