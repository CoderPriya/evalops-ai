# Extend EvalOps for real use cases

## Artifact contract

See the full example in `examples/baseline.json` and the OpenAPI schema. Minimal run (one check and one case):

```json
{
  "name": "Example regression suite",
  "dataset": "banking-sandbox",
  "dataset_version": "1.0.0",
  "candidate": "agent-build-abc123",
  "policy": {
    "name": "authorization policy", "version": "1.0.0",
    "checks": [{"id":"decision", "evaluator":"exact@1", "config":{"path":"decision"}, "critical":true}],
    "min_case_pass_rate": 1.0
  },
  "cases": [{"id":"CASE-001", "input":{"request":"unauthorized access"}, "expected":{"decision":"denied"}, "actual":{"decision":"denied"}, "metadata":{}}]
}
```

Construct gold labels independently of the system under test. Freeze the labelled input set before comparison. Keep case metadata identical across candidates; candidate-specific execution metadata belongs in `actual`. Version dataset changes explicitly. Use an unseen holdout set to check overfitting; evaluate repeatability over multiple stochastic runs rather than treating one run as proof.

## Built-in evaluator registry

| ID | Configuration | Semantics |
|---|---|---|
| `exact@1` | `path` | Strict type and equality at nested dictionary path |
| `numeric@1` | `path`, `abs_tol`, `rel_tol` | Finite numeric tolerance; booleans rejected |
| `required@1` | `paths` | Reject missing, null or empty-string values; zero valid |
| `evidence@1` | optional `evidence_path`, `page_path`, `document_path`, `pages_path`, `expected_phrase_path` | Checks selected source page, gold document/page and quote containment; not general semantic entailment |
| `allowed_tools@1` | `path`, `allowed` | Submitted tool-list membership; not authentication or proof of tool use |

`min_pass_rate` defaults to 1.0. `critical` defaults false. A critical failure blocks the entire run. A case passes only if all checks pass. `min_case_pass_rate` defaults to 0.9. All thresholds are illustrative and must be calibrated against risk and error costs.

## Implement a new evaluator without changing the core

1. Install a trusted Python module alongside EvalOps. Use `evalops/plugins/banking.py` as the template. Define a strict Pydantic config, register `name@version` and return `Outcome(passed, reason)`.
2. Set `EVALOPS_PLUGIN_MODULES=evalops.plugins.banking` (comma-separated for several modules) for both API and worker processes. Compose passes this from `.env`.
3. Add a policy check such as `{"id":"final_state","evaluator":"banking_state@1","config":{"path":"final_state"},"critical":true}` and submit a case with gold and observed state objects.
4. Test positive, negative, missing and invalid inputs. Ensure the plugin is deterministic and side-effect-free; avoid putting sensitive values in reason codes. Add a new evaluator version for behavioral changes.
5. For model-based judges, create a separate bounded execution adapter, store judge prompt/model/version, enforce timeouts and budget, calibrate against expert labels, and report uncertainty/disagreement. Never equate an LLM score with ground truth. The current lease renewal is between cases, so long-running plugins need additional heartbeat support.

## Three realistic next integrations

- **Financial extraction:** public annual reports, label fiscal year/value/unit/section/evidence independently. Add ambiguity, table extraction, restatements, OCR quality and missing-value tests. Compare grounded output against deterministic evidence first; add human/LLM review for ambiguous semantics.
- **Dependency remediation:** isolated open-source fixture repo. Agent exports scanner-before/after, build/test status, changed paths, tool events, retries and final state. Add independent assertions: finding removed, no new critical findings, tests pass, scope of changes respected. Keep arbitrary commands outside EvalOps and require human review before merging.
- **Banking service:** synthetic accounts and in-memory authorized tools. Test denial, stale account data, repeated requests, privacy and final-state correctness. Check actual sandbox state, not the agent's self-report. Authorization is enforced in tools independently of evaluation.

## Integration into an existing CI/CD pipeline

Generate the candidate artifact from your agent test job, then use `evalops run artifact.json --idempotency-key "$GITHUB_SHA" --enforce` against a test EvalOps API with credentials stored in CI secrets. In practice include dataset/policy identity in the idempotency key, especially for multiple suites. A gate must fail closed if evaluation cannot finish. Keep baseline promotion separate and require risk-owner review for high-risk releases. Never auto-deploy a bank workflow solely because this reference gate passes.
