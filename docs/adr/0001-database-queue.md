# ADR 0001: Database-backed durable queue
Status: Accepted for v0.1

Use the same relational database for submission and job state rather than introducing a broker. Atomic persistence, idempotency and lease fencing are the immediate needs. PostgreSQL supports competing workers using row locks. SQLite supports local verification. Trade-offs: polling overhead, at-least-once execution, whole-run recomputation, and shared DB pressure. Revisit after measuring backlog, fairness, throughput and artifact sizes. Kafka is not required merely because the target product may eventually be distributed.
