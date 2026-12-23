# API Pytest & Contract Starter Template

Python API integration and OpenAPI contract testing starter using `pytest`, `httpx`, and `schemathesis`.

## Usage

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
BASE_URL=https://staging.example.test pytest --junitxml=test-results/junit.xml
```
