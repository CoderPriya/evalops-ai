# Verification report

Executed in the authoring environment using Python 3.13.5 and SQLite. The actual API, worker, migrations and CLI were exercised. No external model or client data was used.

| Verification | Result |
|---|---|
| pytest integration and failure-path suite | 11 passed |
| Alembic migration on fresh database | Passed |
| Alembic schema drift check | No new upgrade operations detected |
| Separate API and worker processes + CLI baseline | 12/12 cases, PASS, CLI exit 0 |
| Separate API and worker processes + CLI candidate | 8/12 cases, BLOCK, CLI exit 1 |
| Paired comparison via CLI | Four regressed cases: ESG-003, ESG-007, ESG-010, ESG-011 |

The tests cover end-to-end evaluation, request and evaluator validation, concurrent claims, concurrent idempotency, stale-worker fencing, retry exhaustion, incompatible snapshots, case artifact access, tenant isolation, request size limits and trusted custom plugins.

Not executed: Docker image build/Compose, PostgreSQL integration job, graphical browser interaction, external LLM adapter, load testing, security audit. Those require the appropriate environment and should be validated before further deployment. The CI configuration includes SQLite and PostgreSQL test jobs, but these are not yet executed on GitHub.
