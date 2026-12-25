# Production readiness and verification boundaries

This project is a **production-oriented prototype**. Do not expose it to the public internet or process sensitive financial/customer data as-is. No regulatory compliance, SLA, throughput, security certification or operational readiness is claimed.

| Area | Implemented | Before production |
|---|---|---|
| Durability | DB queue, transaction, lease fencing, retry budget | PostgreSQL integration verified in CI, clock discipline, per-case checkpoints, bounded plugin execution, DLQ operations |
| Deployment | Non-root container, Compose, migrations, persistent volume | Signed images, pinned dependencies/lockfiles, SBOM, vulnerability scanning, deployment rollback, TLS, resource limits |
| Identity | Configured tenant keys, scoped reads | OIDC, per-user roles, secret manager/rotation, database RLS, least-privilege identities, review tenant browser/session behavior |
| Security | Request size cap, no-cache, safe console rendering, no arbitrary tenant code | Ingress rate limits, authentication before body buffering, network segmentation, security tests, penetration test, content handling review |
| Data | Snapshot hashes and retained artifacts | Dataset provenance, encryption, retention/deletion, redaction, audit trails, separate artifact storage, backup/restore, trusted gold labels |
| Evaluation | Deterministic checks, paired comparison, critical gates | Real benchmark data, evaluator calibration, adversarial scenarios, uncertainty and statistical analysis, model/prompt/tool/runtime version tracking |
| Observability | Run state, API process metrics, sanitized worker logs | OpenTelemetry span exporter, queue and worker metrics, SLOs, alerts, protected dashboards, trace sampling |
| Capacity | Worker process separation | PostgreSQL load and failure tests, fair tenant quotas, autoscaling, high availability, cost tracking |
| Release | CLI gate and versioned policy | CI integration against staging, approvals, signed artifacts, escalation, independent risk review |

The API currently stores client-supplied JSON and trusts the origin of gold labels and observed outputs. In regulated environments, provenance must be controlled independently. An evaluator on a submitted tool trace is not a substitute for runtime authorization. The UI is a simple operational console, not a full multi-user enterprise frontend.

## Verification from the authoring environment

- Python 3.13, SQLite, migrations and automated integration tests were executed locally (see `VERIFICATION.md`).
- PostgreSQL and Docker are provided as deployment/CI configurations but Docker and PostgreSQL were unavailable in the authoring environment. They must be run in your own environment; no passing result is claimed.
- The example live-model adapter is optional, unverified against external providers, and requires your own credentials; no paid calls or live agent results are claimed.
