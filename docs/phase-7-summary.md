# AI recommendations

CodePulse can explain a finding, propose a remediation, or summarize a repository. The API resolves evidence server-side using a public repository URL, branch and commit SHA. Finding requests also specify a category and scanner fingerprint. A moved branch returns HTTP 409.

| POST endpoint under /api/v1/repositories/ai | Output |
| --- | --- |
| /explanation | Explanation, possible cause and impacts, uncertainty and confidence |
| /recommendation | Explanation plus suggested changes, estimated effort and verification steps |
| /summary | Coverage, severity and category counts, cited observations and suggested roadmap |

For example, post `{"repository_url":"https://github.com/example/project","commit_sha":"<40-character-commit-sha>"}` to the summary endpoint. Set `regenerate` to true to bypass the ten-minute cache. Each server process retains up to 128 responses and admits 20 uncached requests per minute.

Configure the optional Gemini API key, model, timeout and retry count on the backend. The provider uses Google's [generateContent REST API](https://ai.google.dev/api/generate-content). Prompts distinguish repository data from system instructions. Snippets omit string literal values and comments. The engine checks finding identifiers and suggested file paths. Semantic accuracy and the appropriateness of generated code require repository-owner review.

On 5 December 2026, all 44 focused tests and all 2,215 backend tests passed. Integration tests exercised real repository, scanner, API and provider-adapter code with synthetic repositories and mocked Gemini responses. No paid provider call was made. Missing credentials yield deterministic summary observations, and deterministic prioritization is always available. Cache and rate limits are local to each process.
