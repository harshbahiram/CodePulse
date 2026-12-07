# API reference

The running backend publishes the request schemas, response models and filter types at `/openapi.json`. Interactive documentation is available at `/docs`. The default API prefix is `/api/v1`. The backend root `GET /` supplies application information. In Compose the web gateway serves the SPA at the root.

| Method | Paths relative to the API prefix | Purpose |
| --- | --- | --- |
| GET | `/health`, `/health/db`, `/health/redis`, `/health/ready`, `/health/metrics` | Liveness, dependency checks, readiness and process counters |
| POST | `/auth/register`, `/auth/login` | Create an account or start a session |
| POST | `/auth/refresh`, `/auth/logout` | Rotate or revoke the session |
| GET, PUT | `GET /auth/me`, `PUT /auth/preferences` | Read the profile or replace validated preferences |
| POST | `/auth/sessions/revoke-others` | Revoke the user's other sessions |
| POST, GET | `/scans` | Queue a scan or list owned scans |
| GET | `/scans/overview` | Owner-scoped counts, recent activity, scores and improvements |
| GET | `/scans/{id}`, `/scans/{id}/status` | Stage, progress, timing and availability |
| POST | `/scans/{id}/cancel` | Cancel queued or running work |
| GET | `/scans/{id}/report`, `/scans/{id}/findings`, `/scans/{id}/recommendations` | Read persisted results |
| GET | `/scans/{id}/compare/{previous_id}` | Compare two reports from the same repository |
| GET | `/scans/{id}/export/{format}` | Download PDF, JSON or CSV |
| POST | `/repositories/metadata`, `/repositories/branches`, `/repositories/snapshot`, `/repositories/tree`, `/repositories/files` | Synchronous retrieval |
| POST | `/repositories/intelligence`, `/repositories/quality`, `/repositories/security`, `/repositories/architecture`, `/repositories/performance` | Synchronous commit-bound analysis |
| POST | `/repositories/ai/explanation`, `/repositories/ai/recommendation`, `/repositories/ai/summary` | Commit-checked advice and summaries |

### Queue and read a report

Authenticate using `POST /auth/login` with email and password. Send the returned short-lived access token in the `Authorization: Bearer` header for scan and profile endpoints. The browser keeps the refresh cookie on the authentication path.

Send the following JSON to `POST /scans`. Omitting the options selects all five analyzers with AI off. An optional `Idempotency-Key` header makes retrying an unchanged request safe.

```json
{"repository_url":"https://github.com/pypa/sampleproject","branch":"main","options":{"categories":["intelligence","code_quality","security","architecture","performance"],"include_ai":false}}
```

A successful submission returns HTTP 202 and an ID. Poll the status endpoint and open the report when `report_available` is true. History accepts `repository`, `status`, `since`, `until`, `limit` and `offset`. Findings accept `severity`, `category`, exact `path`, `search` and pagination. List responses contain `total`, `offset`, `limit` and `items`.

A 401 requires session renewal. An unknown or inaccessible scan returns 404. A 409 can indicate unavailable report data, changed repository evidence or a reused request key with different options. A 422 describes invalid input, and a 429 signals a rate or job limit. Use the response's `X-Request-ID` for troubleshooting.
