# Architecture

A browser submits a public GitHub repository to the FastAPI service. The service validates the request, records the owner and options, and returns a scan ID. A separate worker leases the scan row, resolves the branch to a commit, retrieves eligible blobs and runs the selected analyses.

```mermaid
flowchart LR
  Browser --> Web[Nginx and React]
  Web --> API[FastAPI]
  API --> DB[(PostgreSQL)]
  Worker[Supervised Python worker] --> DB
  API --> Redis[(Redis readiness)]
  Worker --> Proxy[HTTPS egress proxy]
  API --> Proxy
  Proxy --> GitHub
  Proxy --> OSV
  Proxy --> Gemini
```

The intelligence, quality, security, architecture and performance analyzers share a retrieval context. Python analyses reuse parsed syntax trees where supported. Each analyzer records execution status, time and coverage. The worker publishes the snapshot, assessments, findings, recommendations and terminal state in one transaction. A lost lease prevents publication.

The browser polls active jobs every two seconds. After publication it reads the persisted report and fetches findings by page. Interactive AI requests recheck the commit before generating advice. Direct repository analysis endpoints remain available for synchronous integrations.

In Compose, the API and worker use a private network. They reach external analysis services through an allowlisted proxy. The gateway publishes the browser port on loopback. PostgreSQL holds durable jobs and audit records. Redis participates in operational readiness. [Database design](database-design.md) · [Deployment guide](deployment-guide.md)
