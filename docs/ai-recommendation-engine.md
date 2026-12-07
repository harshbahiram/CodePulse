# AI recommendations

The scanner determines findings, locations, severity, confidence, fingerprints and category scores. Gemini can explain an existing finding, propose a remediation or summarize a set of scanner observations. The worker optionally saves an executive summary and up to three prioritized fixes with the scan.

The backend builds a bounded evidence record from the rule, permitted path, source tokens around the finding and scanner observations. It filters sensitive paths and credential-like values. The provider uses structured responses, timeouts, bounded retries and an output size limit. The engine checks finding fingerprints, referenced paths and summary evidence. Suggested replacements require repository-owner verification.

A direct request includes the repository URL, branch and commit SHA. Finding-specific requests also require the category and fingerprint. A changed branch head returns 409. Missing credentials or upstream failures are represented explicitly. The summary can fall back to scanner observations and retain provider status. Scores do not depend on provider availability.

Configure `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT` and `GEMINI_RETRIES` on the backend. The controlled integration suite supplies synthetic Gemini responses to verify successful generation and publication without provider charges. [API reference](api-documentation.md)
