# k6 Performance Smoke Template

Lightweight threshold-based smoke test designed to run on staging after deploys or inside CI gates.

## Usage

```bash
k6 run -e BASE_URL=https://staging.example.test smoke.js
```
