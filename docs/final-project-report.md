# CodePulse final project report

**Release acceptance passed on 7 December 2026 on the local `dev-harsh` branch.** The deployed React application submitted public GitHub scans to the FastAPI service, the worker published commit-bound results to PostgreSQL, and the browser opened, exported and compared the resulting reports. Phases 1–10 are complete. The remaining external checks are live Gemini generation and hosted GitHub Actions execution.

## Verification record

| Check | Observed result |
| --- | --- |
| Full backend regression suite | 2,242 passed, 0 failed, on Windows and in the Linux backend image |
| Database integration | Both the performance-only and full-audit cases passed on isolated PostgreSQL. The latter persisted positive findings in all four scored categories, a mock-provider summary and suggested fixes. |
| Frontend components | 20 passed, 0 failed |
| Desktop and mobile Playwright | 2 passed, 0 failed, including keyboard navigation, responsive width, session restoration and download |
| Accessibility | Zero axe WCAG A/AA violations on the tested dashboard |
| Live browser acceptance | Two successful runs, each creating a separate account and two scans |
| Build and consistency | Vite production build, ESLint, Python compilation, Ruff, pip check and Git diff checks passed |
| Security | Bandit passed at medium severity and medium confidence or higher. pip-audit and npm audit found no known vulnerabilities in the checked dependencies. |
| Deployment | Linux backend and frontend images built. PostgreSQL migrated to `0001_audit`. API, worker, database, Redis and web health checks passed. |
| CI | actionlint passed locally. The aggregate job requires successful backend, frontend and container jobs. |

The backend suite reports one dependency deprecation warning from Starlette's HTTPX TestClient integration.

## What the live workflow verified

The acceptance test registered and signed in through the production frontend on loopback. It loaded the branches of `pypa/sampleproject` through the restricted proxy, enabled the layer policy and submitted all five analysis categories. Both scans resolved to commit `621e4974ca25ce531773def586ba3ed8e736b3fc`. Six eligible files were retrieved per scan.

The final pair of report IDs was `ca6c390e9fb242ad87bb4c3717cc29b1` and `815f5c1710d7404eae2230d51f57f9e1`. Intelligence, code quality and performance succeeded. Security recorded incomplete secret-scanner and OSV coverage. Architecture recorded partial module coverage and a skipped layer check. Code quality and performance each scored 100 with complete coverage. Security scored 100 with provisional coverage. Architecture returned a provisional assessment without a numeric score.

Neither scan recorded a finding on this snapshot. The comparison returned zero new, resolved, persistent and unverified findings. The controlled full-audit fixture separately exercised nonempty evidence, scores, saved recommendations, exports and owner isolation. AI was off in the public-repository browser workflow.

The browser opened every report section, downloaded and checked the PDF signature, CSV header and JSON commit, reloaded the saved report, compared the scans and signed out. From `frontend`, run `npm run test:deployment -- http://127.0.0.1:8080` against a disposable local deployment to repeat the live check. [Testing guide](testing-guide.md)

## Architecture, storage and security

React, Vite, Tailwind and Axios provide the browser workspace. Nginx serves the production build and proxies same-origin API calls. FastAPI, SQLAlchemy, Psycopg and Alembic implement the API and persistence. PostgreSQL stores the account, repository and audit records in nine tables and serves as the job queue. Redis is included in Compose readiness. The worker uses expiring leases and atomic publication so a cancelled or expired attempt cannot overwrite a later result. [Architecture diagram](architecture.md) · [Database design](database-design.md)

Accounts use Argon2id password hashes, in-memory access tokens, rotating HTTP-only refresh cookies and revocable sessions. Saved scans are owner-scoped. Source retrieval enforces public visibility, path and size restrictions, and blob integrity checks. Source and dependency manifests are inspected statically. Compose runs the worker with resource limits, a read-only root filesystem and allowlisted HTTPS egress. AI requests use redacted bounded evidence, fingerprint checks and unverified replacement examples. [Security model](security-model.md) · [AI recommendation engine](ai-recommendation-engine.md)

## Analysis inventory

| Rule IDs | Count | Checks |
| --- | ---: | --- |
| CQ-001–015 | 15 | Complexity, function/class size, duplication, unused imports, unreachable code, nesting, mutable defaults, returns and exception handling |
| SEC-001–007 | 7 | Hardcoded password, API key, GitHub token, AWS access-key identifier, private key, connection credential and generic secret detection |
| SEC-008–030 | 23 | Dangerous calls and imports, SQL and command construction, weak cryptography, insecure configuration and deserialization |
| ARCH-001–007 | 7 | Layer policy, incoming and outgoing coupling, cohesion, god modules, direct cycles and multi-module cycles |
| PERF-001–006 | 6 | Nested iteration, membership, sorting, repeated collection work and string concatenation |
| PERF-007–011 | 5 | Repeated queries, writes, commits, unbounded retrieval and individual inserts |
| PERF-012–017 | 6 | Resource cleanup, allocation bounds, redundant copies and whole-file reads |
| PERF-018–023 | 6 | Blocking operations in asynchronous code |
| **Total** | **75** | **Distinct CodePulse rule identifiers** |

Bandit checks and OSV advisories augment the 75 rules. Repository intelligence adds language, framework, manifest, structure, entry-point, symbol and import-graph analysis. Python is the initial source-analysis language. Static performance findings require runtime verification. A controlled 25-window benchmark measured a median of 143.57 ms for independent extraction and 14.83 ms for batched extraction with equal output. [Architecture and performance analysis](architecture-performance-analysis.md) · [Security analysis](security-analysis.md)

## Interfaces and operation

The API publishes 37 method/path operations. These cover service information and health, account/session management, synchronous repository retrieval and analysis, commit-checked AI suggestions and owned scan submission, status, history, reports, filters, comparison and export. The endpoint inventory and sample request are in the [API reference](api-documentation.md).

The frontend includes registration and sign-in, overview, service status, new scan, live progress and cancellation, history/comparison and settings. Each report includes its summary, intelligence explorer, quality, security, architecture, performance and recommendations views. Finding details and downloads are available within the report. [Project summary](project-summary.md)

For local development, configure the backend database, apply Alembic, start the API and worker, and run the frontend with Vite. For the containerized release, provide separate database credentials and run `docker compose up -d --build --wait --wait-timeout 180`. The gateway defaults to loopback port 8080. [Development guide](development-guide.md) · [Deployment guide](deployment-guide.md)

## Git checkpoints

| Commit | Verified milestone |
| --- | --- |
| `5134d56`, `23200b4` | Architecture/performance and AI integration suites |
| `668b87b`, `03e9fdf` | Authenticated scan persistence and isolated PostgreSQL verification |
| `7de1eba` | Browser workspace and desktop/mobile workflow verification |
| `348ff50`, `4e8769f`, `826da9d` | Full-category integration, security hardening and measured optimization |
| `c662b36`, `92c4d30` | Operational telemetry and local Compose deployment |
| `7c0e0cd`, `dc24f55`, `180bb18` | CI, operator guides and live acceptance |

## Limits and optional follow-up

The live run used public GitHub access and a small snapshot. Larger repositories can hit retrieval, parser, scanner or provider limits. Scores and comparisons expose coverage so a missing finding can remain unverified. PDF narratives show up to 100 findings. A worker handles one active job at a time. Operational counters and some rate limits are process-local.

Successful Gemini generation was verified with a mock provider. Hosted CI and remote branch-protection enforcement are unverified. This release was committed locally. Optional follow-up work includes an authenticated Gemini smoke test, hosted branch protection, broader manual accessibility testing, and retention and monitoring policies for long-running installations.
