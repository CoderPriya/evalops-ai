# ADR 0002: Separate agent execution and evaluation
Status: Accepted for v0.1

Accept observed agent artifacts and independently labelled expected outcomes; do not execute user-supplied code or agent tools inside evaluation workers. This isolates trust boundaries and enables any agent framework/language. Deterministic evaluators are the first layer; model judges and human adjudication can be layered later. Trade-off: submitted traces are not independently authenticated, and the current platform cannot guarantee real runtime behavior. Future SDK and provenance are required for high-risk use cases.
