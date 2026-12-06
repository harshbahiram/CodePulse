# Authenticated scans and persistence

An authenticated user can queue a public GitHub repository, follow its progress, cancel active work, retrieve findings, compare scans and export a report. Each repository belongs to one account. Access tokens are short-lived, refresh cookies rotate, and session revocation takes effect in the database.

The initial Alembic migration creates nine tables and verifies against PostgreSQL. Repository snapshots are unique per owner-scoped repository, branch and commit. A scan row records configuration, times and state. Analyzer executions, findings, recommendations and category assessments refer to that scan. Report publication and the terminal state share one transaction.

Run `python -m alembic upgrade head` and `python -m app.worker` from the backend virtual environment. The worker uses PostgreSQL row locks and expiring leases. A supervisor runs each scan in a child process with a ten-minute limit. Each job gets at most three attempts. Cancellation takes effect at stage boundaries, and a cancelled or expired worker cannot publish findings.

On 5 December 2026, the full backend suite passed 2,235 tests. Seventeen focused tests exercised authentication, authorization, migrations, worker failures, findings, history and export. The integration test migrated an isolated PostgreSQL schema, registered two users, completed two scans against mocked GitHub responses, compared the reports and verified all three export formats. Its outer transaction rolled back the entire fixture.

History matching recognizes unique same-rule, same-symbol moves inside one file. Ambiguous matches and disappearances without sufficient coverage remain unverified. PDF reports cap the narrative at 100 findings. Background concurrency is one job per worker process.

On 6 December the database integration test was rerun in a disposable PostgreSQL instance. The fixture can also use a separate database supplied via `CODEPULSE_TEST_DATABASE_URL`. Its default starts a SCRAM-authenticated server on loopback and shuts it down after testing. The full suite passed all 2,235 tests with this isolation in place.
