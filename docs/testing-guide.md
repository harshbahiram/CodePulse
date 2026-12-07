# Testing

From the backend virtual environment, run the full regression suite from `backend`.

```sh
python -m pytest tests -q --tb=short
python -m compileall -q app tests
python -m pip check
python -m bandit -r app -ll -ii -q
```

PostgreSQL integration tests normally launch a disposable loopback server with the local PostgreSQL server binaries. The alternate `CODEPULSE_TEST_DATABASE_URL` must point to a separate test database where the test role can create schemas. Integration tests apply Alembic, queue and process scans, check tenant isolation and roll back their fixture. GitHub, OSV and Gemini test cases use controlled responses.

From `frontend`, run the following.

```sh
npm ci
npm run lint
npm run test
npm run build
npm run test:e2e
npm audit --audit-level=low
```

The browser tests use installed Edge on Windows. On Linux install the browser once with `npx playwright install --with-deps chromium`. Playwright starts Vite on loopback port 4175 and tests desktop and mobile layouts, authenticated navigation, accessibility, scanning and download with controlled responses. The live deployment workflow is documented in the final report.

For the live acceptance check, start a disposable Compose stack, then run `npm run test:deployment -- http://127.0.0.1:8080` from the frontend directory. It creates a random test account and two saved scans of the public `pypa/sampleproject` repository. It requires GitHub connectivity through the egress proxy. The browser follows the real queue, opens the report tabs, validates all three download formats, restores its session and compares the two runs. AI remains off in this live test. The backend PostgreSQL integration test exercises successful AI generation using a controlled provider.

CI uses Ruff for syntax and undefined-name checks, pip-audit for Python advisories, Bandit for application security checks, and a Compose startup test. GitHub repository administrators can require the **Required verification** job in branch protection. Every implementation checkpoint also requires `git diff --check` and a reviewed, credential-checked staged diff.

Run `python -m benchmarks.token_windows` from the backend to compare independent and batched redacted-source extraction on deterministic input. This benchmark measures one processing step and includes an equality assertion.
