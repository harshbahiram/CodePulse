# Security model

**Repository input.** CodePulse accepts public HTTPS GitHub repository URLs. The retrieval service verifies public visibility, resolves a branch to a commit, filters paths, checks file size, decodes UTF-8 and verifies blob hashes. Analysis treats source and manifests as data. Python AST and graph traversal have explicit resource limits. The XML manifest parsers forbid DTDs. Bandit reads isolated temporary files with a bounded subprocess and sanitized environment.

**Accounts and access.** Passwords are hashed with Argon2id. The database stores token digests. Access tokens last 15 minutes, refresh cookies rotate, and signing out revokes sessions. Saved reports, findings, comparisons and downloads require an authenticated owner. The browser renders text through React and keeps access tokens in memory.

**Resource limits.** The API bounds write request bodies to 64 KiB, limits production authentication and repository POST requests per observed peer and limits each owner to ten active jobs. A worker claims one job, renews progress through lease-checked writes and runs each attempt with a ten-minute wall-clock limit. Compose also limits CPU, memory and processes. The API's direct synchronous repository endpoints share the outbound proxy and API process budget.

**External services.** Worker and API egress in Compose is restricted to the GitHub API, OSV and Gemini HTTPS endpoints. Repository dependencies are inspected as manifests. Gemini receives bounded redacted evidence when requested. A finding's fingerprint and proposed paths are validated. Generated examples remain unverified. Accounts cannot configure or retrieve server-side keys through the UI.

**Reporting.** Secret findings use redacted evidence. CSV output protects formula-leading cells, PDF content is escaped and the browser renders examples as text. JSON operational logs use request/scan identifiers and omit credentials, query strings and source. Production access requires TLS at the trusted ingress.

**Limits.** Heuristics may miss issues or produce false positives. OSV coverage depends on supported packages and resolvable versions. A private deployment should restrict access to operational endpoints, monitor queue depth and database storage, set retention rules, and review process-local quotas when adding API replicas.
