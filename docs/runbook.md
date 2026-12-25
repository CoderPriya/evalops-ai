# Operations runbook (local and staging reference)

## Startup checklist

1. Generate distinct API/metrics/DB secrets; ensure `.env` remains untracked. Compose binds API to loopback, DB and workers remain internal.
2. Run `docker compose up --build -d`, then `docker compose ps`. Confirm migration exited zero and API health check passes. `curl http://127.0.0.1:8080/health/ready`.
3. Submit baseline and candidate via dashboard or CLI. Expect 12/12 PASS versus 8/12 BLOCK. Treat mismatches as a regression in the evaluation implementation.
4. Review `docker compose logs api worker migrate`. Logs record run IDs and exception types, not full case payloads by default. Configure protected centralized logging before shared deployment.

## Incident drills

| Drill | Action in disposable local environment | Expected behavior |
|---|---|---|
| Controlled candidate defects | Submit `candidate.json` | Four regressed cases; BLOCK |
| Duplicate submission | Reuse exact idempotency key and body | Same run ID |
| Conflicting retry | Reuse key with altered body | HTTP 409 |
| Tenant access | Configure two keys; request other tenant run | HTTP 404 |
| Worker crash | Stop/kill worker while a sufficiently long job runs; restart | Expired lease reclaims job; stale result rejected |
| Queue stalled | Stop worker, submit a run, start worker | QUEUED then completed |
| DB interruption | Stop local DB, check readiness, restore DB | 503 while unavailable; worker retries polling |
| Bad plugin config | Submit unregistered evaluator or missing required config | HTTP 422 |

Tests simulate lease expiry using a controlled clock; no real process-crash drill was executed in the authoring environment. For reliable crash experiments create a disposable slow plugin and keep timeouts below configured lease where possible.

## Operations settings

| Environment | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `sqlite:///evalops.db` | Use PostgreSQL for shared workers |
| `EVALOPS_API_KEYS` | `{}` (API refuses startup) | JSON key-to-tenant mapping |
| `EVALOPS_METRICS_KEY` | unset | Separate operator key; /metrics disabled if empty |
| `EVALOPS_MAX_BODY_BYTES` | 5 MiB | Application body bound, not a substitute for ingress limits |
| `EVALOPS_LEASE_SECONDS` | 120 | Renewed between cases |
| `EVALOPS_MAX_ATTEMPTS` | 3 | Includes initial attempt |
| `EVALOPS_POLL_SECONDS` | 1 | Queue poll interval |
| `EVALOPS_PLUGIN_MODULES` | unset | Operator-controlled installed modules |

Compose passes core settings, API keys, optional metrics key and plugin modules; add other overrides in Compose environment if required. Scrape `/metrics` with `X-Metrics-Key`; currently API submission requests and process metrics only. Add queue lag, depth, oldest job age, success/failure rates, worker heartbeat, latency histograms and costs before staging SLOs.

## Backup and restore

Compose persistent volume is not a backup. For an isolated local demo use `docker compose exec -T db pg_dump -U evalops -d evalops -Fc > evalops-backup.dump`; protect the output as it includes case artifacts. Restore only into a fresh disposable target and validate the baseline and record counts. For actual environments implement encrypted managed backups, point-in-time recovery, retention and recovery drills. Never use real client artifacts in this prototype without approval.
