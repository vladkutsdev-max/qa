# Restful-Booker API & SQL Persistence Showcase

Zero-dependency Python API test suite verifying [`https://restful-booker.herokuapp.com`](https://restful-booker.herokuapp.com) alongside relational SQLite integrity and reconciliation assertions.

## Covered Flows (`10` Automated Checks)

- **Health & Auth Token Contract:** `/ping` readiness (`201`) and `/auth` valid token vs invalid credentials (`Bad credentials`).
- **CRUD & Contract Validation:** Schema validation across `POST /booking`, `GET /booking/{id}`, `PUT`, `PATCH`, query filtering, and `DELETE` (`404` post-deletion).
- **Authorization & Negative Boundaries:** Unauthenticated `PUT`/`DELETE` blocked (`403 Forbidden`), incomplete payload rejection (`>= 400`), missing booking (`404`).
- **SQL Persistence Verification:** Parameterized SQLite audit assertions verifying API `CREATE` -> `PATCH` -> `DELETE` state reconciliation and `CHECK (checkout > checkin)` / `CHECK (totalprice >= 0)` relational constraints.

## Run Locally

```bash
python3 -m unittest discover -s tests -v
```
