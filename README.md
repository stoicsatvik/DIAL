# DIAL — Deterministic Intelligence and Action Layer

Research infrastructure for evaluating proposed agent actions, enforcing verified contracts, and eliminating unnecessary inference.

## Research workstreams
- Action-space discovery: inventory tools, schemas, dependencies and errors from recorded trajectories.
- Deterministic evaluation: authorization, prerequisites, freshness, redundancy, idempotency and explicit unknown outcomes.
- Workflow compilation and recovery: only verified deterministic transitions.
- Evaluation: task-disjoint shadow replay followed by controlled live comparisons; report cost, latency, completion and incorrect interventions.

Offline opportunities are not demonstrated live savings or reliability improvements. No context compression is in scope. Never execute recorded commands during replay.

Raw datasets, credentials, private traces and local environments must remain outside this public repository. Publish only reviewed source, aggregate evidence and reproducible acquisition instructions. No paid inference by default.

Status: research initialization; implementation and validation pending.
