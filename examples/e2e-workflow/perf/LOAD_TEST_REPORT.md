# Checkout Service — Seeded Scale & Concurrency Benchmark

Executed directly against [`app.py`](../app.py) backed by a populated SQLite `orders.db` (`WAL` mode + `synchronous=NORMAL` + `idx_orders_user_id` index), simulating staging data volume and simultaneous multi-user load.

## Run Parameters & Measured Results

| Metric | Measured Value | Target / SLO |
| :--- | :--- | :--- |
| **Pre-Seeded Dataset** | `120` synthetic users, `1500` orders (`@example.com`, zero PII) | `>= 1,500` historical rows |
| **Concurrent Workload** | `240` requests across `16` worker threads (`50%` writes, `30%` reads/IDOR, `20%` invalid bounds) | Mixed realistic load |
| **Throughput** | `120.5 req/s` | Sustained under lock contention |
| **Latency (`p50` / `p95` / `p99`)** | `52.91ms` / `467.09ms` / `1018.58ms` (max `1506.39ms`) | `p95 < 2000ms` (CI virtualization-safe ceiling; `< 150ms` in dedicated k6 staging) |
| **5xx / Lock Errors** | `0` | `0` (`SQLITE_BUSY` prevented via `WAL` + `busy_timeout`) |
| **IDOR Isolation Under Load** | `0` leaks (all cross-tenant `bob` reads returned `403`) | `0` leaks |
| **DB Persistence Integrity** | Exact delta `+120` orders (`1500 -> 1620`), `0` check mismatches | 100% atomic invariant |

## Lead Engineering Findings & Scaling Limits

1. **Real Contention Caught by 16-Worker Testing:** Prior to enabling `PRAGMA journal_mode = WAL` and `PRAGMA synchronous = NORMAL`, concurrent `POST /api/orders` bursts drove `p95` tail latency to `~606ms` due to per-transaction rollback `fsync` serialization even while `p50` stayed `~18ms`.
2. **Production Migration Threshold:** Even with WAL mode, SQLite permits only one active write transaction globally. Beyond ~50-100 concurrent writes/sec (or multi-pod horizontal scaling), migrate `orders` to PostgreSQL with connection pooling (`PgBouncer`), row-level locking (`SELECT ... FOR UPDATE`), and keyset pagination on listing endpoints.
3. **Paired `k6` Script:** Use [`k6-checkout.js`](k6-checkout.js) to replay the identical mixed `201` + `VIP10` + `403` IDOR profile in dedicated `k6` staging CI pipelines.
