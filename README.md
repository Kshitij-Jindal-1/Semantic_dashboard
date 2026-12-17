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

The chat answers a few set questions with no key. The suggestions on the page are those questions. To use a live model later, set `LLM_API_KEY` before `runserver`. `LLM_BASE_URL` defaults to `https://api.openai.com/v1` and `LLM_MODEL` defaults to `gpt-4.1-mini`. The endpoint must accept OpenAI chat-completions tool calls. Clear the key to go back to offline answers.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## What is not in this version

There is no scored 40-question run against a live model, and no hosted deployment. The offline chat is the default.
