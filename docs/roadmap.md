# Evolution roadmap

Treat this as a product and architecture laboratory, not an infrastructure shopping list. Progress using measurable exit criteria and document each decision as an ADR.

| Milestone | Scope | Acceptance evidence |
|---|---|---|
| v0.1 foundation (this repo) | Async deterministic task evaluation, snapshots, gate, console, compare | Reproducible PASS/BLOCK; automated failure tests |
| v0.2 data and agent integrations | 50–100 independently labelled public ESG cases, real model adapter, model/prompt versions, repeat runs | Holdout results with uncertainty; evidence errors and cost measured |
| v0.3 evaluation quality | Judge calibration, human review queues, abstentions, slice-level metrics | Judge vs human agreement; documented error types |
| v0.4 execution reliability | Trace SDK, OpenTelemetry export, per-case jobs, timeouts, heartbeats, retry classification | Crash recovery and load-test reports; no stale writes |
| v0.5 governance | OIDC/RBAC, tenant RLS, evidence provenance, signed dataset versions, audit, retention | Security review; adversarial and isolation tests |
| v0.6 multi-domain | Remediation and banking sandbox integrations; final-state evaluation | Reusable plugin contracts and real task completion metrics |
| v1.0 staging readiness | Deploy to cloud staging, encrypted storage, backup/restore, quotas, SLOs, pinned dependencies, SBOM | Independent threat review, staging load tests and recovery drill |

### Proposed first sprint (one week)

- Day 1: Run this repo, read ADRs, publish a private GitHub repo and establish required CI checks.
- Day 2: Inspect baseline/candidate data and write a first failure postmortem (incorrect citation).
- Day 3: Collect 3 public reports and label 10–20 cases; document sampling methodology and document permissions.
- Day 4: Adapt your own extraction agent, capture actual output without accessing gold labels, run comparisons.
- Day 5: Add one evaluator for fiscal-period ambiguity, tests and ADR. Review limitations and decide next milestone.

### Architecture review questions

Why a database-backed queue rather than Kafka? What is the durability guarantee? Which evaluation signals can be trusted? What is the cost of false acceptance vs false rejection? How does gold drift affect regression measurement? How do evaluators fail safely? When is a tenant boundary insufficient? What data should never enter evaluation logs? When does the system need asynchronous case-level fan-out? How would you demonstrate value to an AI risk owner?
