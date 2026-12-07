# Phase 10 verification

- Windows and Linux backend runs passed 2,242 tests each against isolated PostgreSQL. One Starlette TestClient dependency deprecation warning remains.
- All 20 frontend component tests and both desktop/mobile browser scenarios passed. The Vite production build and ESLint passed.
- The security review added request and outstanding-job limits and hardened XML parsing. Bandit passed at the medium-severity, medium-confidence threshold. The installed backend and frontend dependency advisory checks returned no known vulnerabilities.
- The deterministic source-window benchmark produced identical output. On the verification host, the seven-run median for 25 windows in a 1,500-line file decreased from 143.57 ms to 14.83 ms.
- Compose built both Linux images, migrated PostgreSQL to `0001_audit`, and reported the API, worker, Redis, PostgreSQL and web gateway healthy. Public GitHub branch retrieval succeeded through the restricted proxy.
- GitHub Actions defines backend, browser and Compose jobs plus an aggregate required check. The workflow passed local actionlint validation. Hosted enforcement depends on branch protection configured by the repository owner.

The release acceptance record contains the live scan, export and comparison results. [Testing guide](testing-guide.md)
