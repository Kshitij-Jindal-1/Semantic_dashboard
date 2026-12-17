# Semantic dashboard

A small customer-experience analytics app. You sign in as a role, and every number on the page is compiled from a semantic model over a synthetic DuckDB warehouse. The model does not let the page write SQL. A driver card shows why a metric moved, as mix versus rate, with no API key.

The data is fictional. Today is fixed at 2026-12-01.

## Run it

From this folder, in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
$env:DEBUG = "1"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8010
```

Open http://127.0.0.1:8010 and sign in as one of:

- `support.west` sees West ticket metrics and CSAT
- `cs.east` sees East metrics except MRR
- `finance` sees MRR and churn for every region

The demo password is `demo-pass-2026`. Override it with the `DEMO_PASSWORD` environment variable before `seed_demo`.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## What is not in this version

There is no live language model, no scored question set, and no hosted deployment. The chat box says so. Those are a later phase.
