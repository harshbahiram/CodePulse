# Architecture and performance analysis

Phase 6 adds seven architecture checks and 23 performance checks for Python source. Architecture reports describe layers, coupling, cohesion, complex modules and dependency cycles. Performance checks identify potential algorithmic, database, memory, resource and synchronous I/O issues.

Each endpoint builds a commit-pinned repository context. A shared analysis session can run both reports over the same parsed files. Graph edges retain their original import lines. Analyzer failures produce partial results and sanitized warnings. Assessments use deduplicated severity- and confidence-weighted findings, expose dimension penalties and withhold perfect scores for incomplete scans.

The full backend suite passed 2,171 tests on 4 December 2026, including the PostgreSQL health check. The 106 focused checks covered the endpoints, graph integration, score behavior, coroutine checks, resource rules and failure isolation. Verification used synthetic repositories and mocked GitHub transport. Frontend lint and the production build passed during the initial audit.

Known limits include Python-only source analysis, heuristic resource ownership and conservative static call resolution. The layer dependency policy is optional. Files omitted by retrieval and parsing limits affect coverage. Static scores do not measure runtime behavior.
