# Architecture and design rationale

## Product boundary

AI teams produce task artifacts; EvalOps measures observable outcomes and release risk. An evaluation platform is not the agent orchestration platform, runtime authorization system, ground-truth authority or deployment approver. This version focuses on an offline evaluation control plane with persisted experiments.

```mermaid
flowchart LR
  A[Agent or CI pipeline] -->|Task artifacts + policy| API[FastAPI control plane]
  UI[Browser console / CLI] --> API
  API -->|Transactional insert + read| DB[(PostgreSQL)]
  W[Evaluation workers] -->|Claim, renew, fenced completion| DB
  W --> E[Versioned evaluator registry]
  E --> D[Deterministic checks]
  E --> P[Trusted domain plugins]
  DB --> API
  API -->|Run results and paired regression| UI
  UI --> G[Release review / CI gate]
```

## Functional flow

1. Agent or pipeline exports observed output, trusted gold labels, input and a policy. An idempotency key prevents duplicated job submission for the same tenant.
2. API validates schema and registered evaluator configurations, computes request, dataset and policy hashes, and commits a QUEUED run before acknowledgement.
3. A worker claims an eligible run. PostgreSQL uses row-level locking with SKIP LOCKED; conditional update fences competing claims. A UUID lease token identifies the current owner. SQLite is for development only.
4. The worker renews the lease between cases, calls trusted evaluators and computes the policy decision. A failed check is a legitimate result, not a retryable worker exception.
5. Results commit atomically only if the worker still holds an unexpired lease. Crashed jobs are reclaimed after lease expiry. Exceptions requeue with bounded backoff, then become FAILED.
6. An authorized user inspects metrics, case-level reasons and original artifacts. Paired comparison rejects different gold inputs or policy snapshots. CI can fail when a release gate blocks.

```mermaid
stateDiagram-v2
  [*] --> QUEUED
  QUEUED --> RUNNING: Claim + lease
  RUNNING --> RUNNING: Renew / expired lease reclaimed
  RUNNING --> QUEUED: Retryable exception
  RUNNING --> COMPLETED: Fenced result commit
  RUNNING --> FAILED: Retry budget exhausted
  QUEUED --> FAILED: Attempt budget exhausted
  COMPLETED --> [*]
  FAILED --> [*]
```

## Important invariants

- Tenant ID comes from authenticated server-side configuration, never a user-provided tenant ID. Every run lookup and list is scoped by tenant. The queue is shared by trusted workers.
- `(tenant, idempotency_key)` is unique. Same payload returns same run; changed payload returns 409.
- Dataset hash includes name, version, sorted case IDs, input, expected, and case metadata, but excludes candidate outputs. Policy hash includes evaluator IDs/configs/thresholds. Request hash includes the whole payload. These are content fingerprints, not digital signatures.
- At-least-once job execution is intentional; no exactly-once side-effect claim. Evaluators must be pure/idempotent or implement their own external-call deduplication. Only the current lease owner can persist completion.
- `COMPLETED` and `PASS` are separate concepts. All critical checks must pass on every case regardless of configured aggregate threshold. Empty datasets are rejected. Invalid or absent values fail checks rather than silently disappearing from the denominator.
- Evaluator version identifiers are part of the policy. Never change evaluator semantics without a new version. Pin the application image/build and evaluator version in a real experiment registry.

## Persistence model

The runs table stores identity, tenant, idempotency key, hashes, serialized immutable-by-API request, state, attempts, availability, lease token/expiration, timestamps, result JSON and sanitized error code. The API does not offer mutation or deletion of historical records. This is not cryptographic immutability or an audited retention system. In a larger deployment split dataset, experiment, result and artifact tables; store large documents and traces in encrypted object storage and use retention policies.

## Failure domains and scaling

| Failure | Behavior / trade-off |
|---|---|
| Client retries submission | Idempotency conflict or original run |
| Worker dies mid-run | Expired lease reclaimed; whole run recomputed |
| Worker resumes after expiry | Lease fencing rejects stale result |
| Plugin throws | Bounded retry; sanitized error; eventual FAILED |
| Database unavailable | API readiness fails; worker backs off |
| Candidate fails check | COMPLETED + BLOCK, not a worker retry |
| Long external evaluator call | Can outlive lease; add heartbeat and bounded timeouts before enabling slow plugins |
| Large workloads | Queue polling and large JSON rows become bottlenecks; benchmark first, then partition cases and move artifacts out of DB |

For multiple workers, use PostgreSQL and synchronized clocks. Lease timestamps currently use application wall time; database time or robust distributed lease semantics should be adopted before critical deployments. A database-backed queue minimizes operational complexity for the initial slice; move to a broker only when measured throughput and isolation requirements justify it.

## Security boundary

Trusted operator-installed code may access evaluation artifacts; never import tenant-supplied plugins or run arbitrary code in these workers. API credentials currently represent tenants, not individual users or fine-grained roles. Shared DB credentials bypass application isolation, so production needs least privilege, separate roles, RLS or dedicated storage as required, external identity, secret rotation, audit, TLS and redaction. Submitted tool traces and expected labels are trusted inputs in this version; authenticate provenance and collect server-side traces before treating them as evidence for high-risk actions.
