# ADR 0003: Versioned evaluation policy and hard gates
Status: Accepted for v0.1

Store content fingerprints for dataset and policy; compare candidates only on matching snapshots. Require every critical check to pass regardless of averages. Keep worker failure separate from task failure. Trade-off: strict equality of fingerprints rejects comparisons across intentionally revised datasets/policies; use a new baseline to handle evolution. Statistical confidence and human signoff remain separate release considerations.
