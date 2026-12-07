# Database design

Revision `0001_audit` creates nine tables. Apply it before starting an API or worker process.

| Table | Responsibility and relationships |
| --- | --- |
| users | Account email, Argon2id password hash, profile and scan preferences |
| login_sessions | Owner, unique access and refresh digests, expiration and revocation |
| repositories | Canonical GitHub name and URL, unique per owner and full name |
| repository_snapshots | Repository, branch, commit SHA and selected metadata, unique per repository/branch/SHA |
| scans | Repository, requested options, optional snapshot, state, progress, attempts and lease |
| analyzer_executions | One row per scan and analyzer, including retrieval, coverage, result and duration |
| scan_findings | One row per scan and fingerprint, indexed by scan, category and severity |
| scan_assessments | Score details per scan and category |
| scan_recommendations | Saved summary or fix, optionally linked to a finding in the same scan |

A composite foreign key ties a scan's snapshot to its repository. Request keys are unique within a repository. The API locks the owner row while checking submission quotas and idempotency. The queue index supports worker selection, and the history index supports repository timelines. Workers claim with row locking, skip locked rows and use an expiring token as a write fence.

Compose runs Alembic with the bootstrap account. Its initialization SQL grants the application role DML privileges on tables created by migrations. Local development can use a role that owns its dedicated development database. Test migrations use a separate PostgreSQL database and a rollback schema. [Development guide](development-guide.md)
