# Project summary

CodePulse audits public GitHub repositories at a recorded commit. A user registers, selects a repository and branch, chooses analyses, and follows the job until its report is available. The history view compares scores and finding fingerprints between scans owned by that user.

| Capability | Delivered scope |
| --- | --- |
| Repository intelligence | Language and framework detection, package manifests, entry points, Python symbols, searchable tree and import graph |
| Code quality | 15 CodePulse rules plus complexity, duplication and maintainability metrics |
| Security | 30 CodePulse rules, Bandit observations, OSV advisories, coverage and remediation |
| Architecture | Seven checks across layers, module relationships, cohesion and cycles |
| Performance | 23 static checks across algorithmic, database, resource, memory and asynchronous behavior |
| Audit workflow | Persisted results, partial coverage, status, cancellation, preferences, AI suggestions, comparison and PDF/JSON/CSV export |

The 75 CodePulse rule identifiers exclude external Bandit tests and OSV advisories. Source-level checks focus on Python. Statistics for other languages and package ecosystems reflect repository intelligence and manifest support. [Architecture](architecture.md) · [Development guide](development-guide.md) · [Deployment guide](deployment-guide.md)
