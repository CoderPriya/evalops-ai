# EvalOps AI

**A production-oriented reference platform for AI agent evaluation, reliability and release governance.**

EvalOps accepts versioned task artifacts from any AI agent, evaluates them asynchronously using trusted, extensible checks, records reproducible results and blocks releases when a policy fails. It is an independent open-source portfolio project, not affiliated with any financial institution.

**Status:** v0.1 foundation. Functional evaluation vertical slice, not a certified or fully hardened production service. The bundled ESG benchmark is synthetic. See [limitations](docs/production-readiness.md) and [architecture](docs/architecture.md).

## What is implemented

- FastAPI REST API, OpenAPI documentation, browser console and CLI.
- Separate workers, durable database-backed job queue, bounded retries, lease renewal, stale-worker fencing, tenant-scoped idempotency.
- PostgreSQL 16 Compose profile; SQLite for fast local development; Alembic migrations.
- Immutable-by-API run snapshots with SHA-256 dataset and policy hashes; paired comparison and failed-case inspection.
- Five built-in versioned evaluator types, configurable per-check thresholds, critical hard gates, case pass-rate gate, example trusted banking plugin.
- API-key tenant separation, request body limit, validation error redaction, no-cache API responses, optional operator metrics endpoint.
- 12-case synthetic ESG benchmark, deterministic extraction adapter, four deliberately injected regressions, optional live-model adapter.
- Automated tests and GitHub Actions matrix including a PostgreSQL integration job.

## 1. Run with Docker Compose (recommended)

Prerequisites: Docker Engine/Desktop and Compose v2. From the repository root:

```bash
cp .env.example .env
```

Edit `.env`: set `POSTGRES_PASSWORD` to a long random URL-safe alphanumeric password; replace the sample API key with a long random secret. Generate either with `python -c "import secrets; print(secrets.token_hex(24))"`. Keep the API key JSON mapping valid. Never commit `.env`.

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f worker
```

Open **http://127.0.0.1:8080** for the real evaluation console. Enter your configured tenant key. Submit `examples/baseline.json`, refresh when completed, and repeat with `examples/candidate.json`. Inspect the failed cases and compare the completed runs. API docs: http://127.0.0.1:8080/docs.

Stop with `docker compose down` (database volume preserved). `docker compose down -v` destroys local records. Scale the worker with `docker compose up -d --scale worker=3`; no port is published by workers. Do not use SQLite for a scaled deployment.

## 2. Run locally without Docker

Python 3.11–3.13. Bash examples; use `$env:NAME = 'value'` in PowerShell rather than `export`.

```bash
python -m venv .venv
source .venv/bin/activate             # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e '.[test]'
export DATABASE_URL=sqlite:///evalops.db
export EVALOPS_API_KEYS='{"local-demo-key-please-change":"demo"}'
alembic upgrade head
uvicorn evalops.api:app --host 127.0.0.1 --port 8080
```

In a second terminal, activate the same environment and use the same database URL:

```bash
export DATABASE_URL=sqlite:///evalops.db
python -m evalops.worker
```

In a third terminal:

```bash
export EVALOPS_API_KEY=local-demo-key-please-change
# Use the same secret you configured in the API.
evalops run examples/baseline.json --enforce
evalops run examples/candidate.json --enforce
# Second command intentionally exits 1 because the policy blocks release.
evalops compare BASELINE_RUN_ID CANDIDATE_RUN_ID
```

Replace IDs with those printed by each run command. Without `--enforce`, a completed but blocked run exits 0 (useful for experimentation); failed jobs exit 1, transport errors exit 2. Use `--idempotency-key` for safe resubmission of the exact same artifact. Docker users can use the browser without installing Python locally.

## 3. Expected benchmark outcome

| Metric | Baseline | Candidate |
|---|---:|---:|
| Cases passing all checks | 12/12 | 8/12 |
| Case pass rate | 100% | 66.7% |
| Incorrect numerical value | 0 | 1 |
| Incorrect citation | 0 | 1 |
| Disallowed tool in submitted trace | 0 | 1 |
| Missing unit | 0 | 1 |
| Release decision | PASS | BLOCK |

These are deterministic test outcomes, **not** measured LLM quality or real-world performance. An allowed-tool check evaluates submitted artifacts; it is not a runtime authorization mechanism.

## 4. Extend to a real AI agent

The platform deliberately separates evaluation from the agent's execution. Your agent runs in its own sandbox or trusted environment, exporting a JSON case artifact with `input`, independently labelled `expected`, and observed `actual` (including final state, citations, tool traces or other evidence). The versioned policy defines which checks apply. See [contract and extension guide](docs/extension-guide.md).

```bash
python examples/generate_esg.py         # reproducible synthetic examples
# Optional: trusted OpenAI-compatible endpoint. This may incur model costs.
export MODEL_BASE_URL=https://YOUR-TRUSTED-ENDPOINT/v1
export MODEL_API_KEY=YOUR_SECRET
python examples/llm_adapter.py --model YOUR_MODEL --output model-run.json
evalops run model-run.json --enforce
```

The optional adapter is not needed for the reference benchmark and has not been tested against a live model provider. It passes synthetic text, does not execute external tools and records model/parse failures as failed cases. Do not send real confidential data without authorization. Add provider adapters, model/prompt/tool version capture and independent gold labelling before evaluating production systems.

## 5. REST endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health/live`, `/health/ready` | Process and DB readiness |
| GET | `/` and `/docs` | Console and OpenAPI |
| POST | `/v1/runs` | Submit a run, with `Idempotency-Key` |
| GET | `/v1/runs?limit=50` | Tenant run listing |
| GET | `/v1/runs/{id}?details=true` | Summary and optional check results |
| GET | `/v1/runs/{id}/cases/{case_id}` | Authorized input/expected/actual artifact |
| POST | `/v1/comparisons` | Paired baseline/candidate comparison |
| GET | `/metrics` | Optional operator-only API process metrics (`X-Metrics-Key`) |

All `/v1` endpoints require `X-API-Key`. Comparisons require the same dataset and policy snapshot hashes. Completed is a processing status, not a release approval. A successfully completed evaluation can block a release.

## 6. Verify and publish

```bash
pytest
alembic check
# Run against a dedicated disposable PostgreSQL test DB (tests delete run rows):
# TEST_DATABASE_URL=postgresql+psycopg://... pytest

git init -b main
git add .
git diff --cached --stat
git commit -m "Initial production-oriented EvalOps foundation"
git remote add origin https://github.com/YOUR_USERNAME/evalops-ai.git
git push -u origin main
```

Create an empty GitHub repository first. Review staged files to ensure credentials, databases and confidential documents are not present. GitHub Actions will run tests; set branch protection and require the verification jobs before merging. The included MIT license is a suggested open-source license; review or replace it before publishing.

## 7. Repository map

```
evalops/             API, models, evaluators, queue, worker, CLI, console
  plugins/          Trusted custom evaluator example
alembic/             Database migrations
examples/            Benchmark generator, datasets, optional model adapter
tests/               Integration, failure and concurrency tests
docs/                Architecture, extension guide, runbook, roadmap, ADRs
.github/workflows/   CI verification
compose.yaml         PostgreSQL + migration + API + worker
Dockerfile           Non-root Python service image
```

Next: [architecture](docs/architecture.md) · [extension guide](docs/extension-guide.md) · [operations runbook](docs/runbook.md) · [roadmap](docs/roadmap.md) · [production readiness](docs/production-readiness.md).
