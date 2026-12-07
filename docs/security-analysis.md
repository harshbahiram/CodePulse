# CodePulse Security Analysis Engine

## Release behavior

The security analyzer combines 23 Python AST rules, seven secret-detection rules, Bandit and OSV. Authenticated background scans persist scanner coverage, scores, findings and remediation at the recorded commit. The direct repository endpoint also supports synchronous use. The numbered sections below preserve the implementation history of Phase 5. See the [security model](security-model.md) for deployed boundaries and the [API reference](api-documentation.md) for current endpoints.

## Objective

Identify potential security weaknesses in public
GitHub repositories without executing repository code.

## Architecture

The security analysis engine reuses:

- RepositoryContextService
- Python AST parser
- BaseRule
- RuleRegistry
- RuleEngine
- Finding schemas

Security-specific components include:

- BaseSecurityRule
- SecurityFinding
- SecurityMetadata
- VulnerabilityReference
- SecurityAnalysisStatistics
- SecurityAnalysisResult
- Security policy
- Security redaction utilities

## Planned Scanners

1. Custom Python AST security rules
2. Hardcoded secret scanner
3. Bandit
4. OSV dependency vulnerability scanner

## Vulnerability Classification

Security findings support CWE, CVE, GHSA and OSV
identifiers.

CVSS scores are optional and require a source
and version.

Custom static analysis findings do not receive
invented CVE identifiers or CVSS scores.

## Rule Identifiers

- SEC: Custom security rules
- BANDIT: Bandit findings
- DEP: Dependency vulnerability findings

## Security Principles

- Never execute untrusted repository code.
- Never intentionally expose detected credentials.
- Do not include raw secret values in fingerprints.
- Avoid logging repository source code.
- Do not install repository dependencies.
- Apply controlled repository retrieval limits.
- Treat static findings as potential weaknesses.
- Preserve analysis coverage information.

## Redaction

Detected credential values must be replaced
with [REDACTED].

The redaction utility replaces known literal
values and does not guarantee detection of
unknown or transformed secrets.

## Current Status

Step 5.1 establishes the security foundation.

Actual vulnerability detection rules are
implemented in subsequent steps.

## Known Limitations

- Security-specific limits are not yet enforced
  by dedicated scanners.
- No complete secret detection implementation.
- No data-flow or taint analysis.
- No Bandit integration.
- No OSV integration.
- No security risk scoring.
- No security analysis API.
- No hard process isolation.

## Next Step

Step 5.2 - Hardcoded Secrets Detection.
## Step 5.2 - Hardcoded Secrets Detection

### Components

- SecretScanner
- SecretPattern
- SecretScanResult
- SecretScanStatistics
- Shannon entropy utility

### Detection Rules

| Rule ID | Description |
|---------|-------------|
| SEC-001 | Potential hardcoded password |
| SEC-002 | Potential hardcoded API key |
| SEC-003 | Potential GitHub access token |
| SEC-004 | Potential AWS access key identifier |
| SEC-005 | Potential private key material |
| SEC-006 | Potential database credentials |
| SEC-007 | Potential generic hardcoded secret |

### Detection Techniques

- Regular expression matching
- Credential variable name classification
- Python AST inspection
- Shannon entropy calculation
- Placeholder filtering
- Finding deduplication

### Resource Protection

- Maximum source file size
- Maximum source line length
- Maximum scanned files
- Maximum scanned bytes
- Per-file finding limits
- Repository finding limits
- Warning limits

### Security Guarantees and Requirements

The scanner does not execute repository source
or authenticate using detected credentials.

Raw credential values are not intentionally
included in generated findings.

Credential validity is not verified.

### Known Limitations

- Existing repository retrieval exclusions apply.
- Git history is not scanned.
- Encoded secrets are not decoded.
- Dynamic credential construction is not resolved.
- Unquoted configuration values have limited coverage.
- Provider patterns require ongoing maintenance.
- Multiple same-rule findings on one line may
  be merged.
- Entropy thresholds are heuristic.
- Potential false positives and false negatives.
- Hard process isolation is not implemented.

### Next Step

Step 5.3 - Dangerous Python Function Detection.
## Step 5.3 - Dangerous Python Function Detection

### Components

- FunctionCallDiscovery
- ImportBindingDiscovery
- FunctionCall
- CallResolution
- ArgumentKind
- BaseDangerousFunctionRule

### Security Rules

| Rule ID | Description | CWE |
|---------|-------------|-----|
| SEC-008 | Potentially unsafe eval usage | CWE-95 |
| SEC-009 | Potentially unsafe exec usage | CWE-95 |
| SEC-010 | Dynamic code compilation | CWE-95 |
| SEC-011 | Dynamic module imports | CWE-470 |

### Detection Techniques

- Python AST function-call discovery
- Qualified function name resolution
- Import alias resolution
- Conservative shadowing detection
- Argument classification
- Contextual severity assignment

### Security Considerations

- Repository source code is never executed.
- Raw argument values are omitted from findings.
- Findings use fixed message templates.
- Custom findings do not receive invented CVSS scores.
- Dynamic arguments are not automatically considered
  untrusted input.

### Known Limitations

- File-wide rather than scope-aware name resolution.
- No flow-sensitive binding resolution.
- No complete data-flow or taint analysis.
- Indirect function aliases are not resolved.
- Starred arguments have limited coverage.
- Potential false positives and false negatives.
- Dynamic import and compilation findings require
  contextual review.

### Current Detection Inventory

- 7 secret detection rule identifiers.
- 4 registered AST security rules.
- 15 existing code quality rules.

### Next Step

Step 5.4 - SQL Injection Analysis.
## Step 5.4 - SQL Injection Analysis

### Components

- AssignmentTracker
- AssignmentBinding
- TrackedCall
- SQLExpressionAnalyzer
- SQLExecutionAnalyzer
- SQLConstructionType
- BaseSQLInjectionRule

### Security Rules

| Rule ID | Description | CWE |
|---------|-------------|-----|
| SEC-012 | SQL f-string construction | CWE-89 |
| SEC-013 | SQL concatenation | CWE-89 |
| SEC-014 | SQL string formatting | CWE-89 |
| SEC-015 | Dynamic SQL execution | CWE-89 |

### Detection Techniques

- Python AST inspection
- SQL keyword recognition
- Database execution method recognition
- Basic assignment tracking
- Assignment chain resolution
- Query construction classification
- Parameter argument recognition

### Security Considerations

- Repository source code is never executed.
- Database queries are never executed.
- Raw SQL and argument values are omitted
  from finding evidence.
- Findings represent potential weaknesses.
- Parameter presence does not guarantee
  that dynamic SQL construction is safe.

### Known Limitations

- No complete SQL parser.
- No complete taint analysis.
- No runtime database type inference.
- Limited control-flow tracking.
- No interprocedural analysis.
- Assignment snapshot memory overhead.
- Potential false positives and false negatives.

### Current Detection Inventory

- 7 secret detection identifiers.
- 8 registered AST security rules.
- 15 existing code quality rules.

### Next Step

Step 5.5 - Command Injection Analysis.
## Step 5.5 - Command Injection Analysis

### Components

- CommandExpressionAnalyzer
- CommandExecutionAnalyzer
- ShellConfigurationAnalyzer
- CommandExecution
- CommandConstructionType
- ShellMode
- BaseCommandInjectionRule

### Security Rules

| Rule ID | Description | CWE |
|---------|-------------|-----|
| SEC-016 | Potentially unsafe os.system | CWE-78 |
| SEC-017 | Subprocess shell configuration | CWE-78 |
| SEC-018 | Dynamic shell command | CWE-78 |
| SEC-019 | Potentially unsafe os.popen | CWE-78 |

### Detection Techniques

- Python AST inspection
- Qualified function name resolution
- Import alias resolution
- Assignment tracking
- Command expression classification
- Explicit and implicit shell detection
- Unknown shell configuration detection

### Security Considerations

- Repository commands are never executed.
- Raw command values are omitted from findings.
- Security findings represent potential weaknesses.
- Shell-disabled execution is not automatically secure.
- Static commands may receive security review findings.
- Rule conditions prevent overlapping command findings.

### Known Limitations

- No complete taint analysis.
- No interprocedural command tracking.
- Limited control-flow analysis.
- No complete shell syntax parser.
- No argument injection analysis.
- Limited platform-specific execution analysis.
- Potential false positives and false negatives.

### Current Detection Inventory

- 7 secret detection identifiers.
- 12 registered AST security rules.
- 19 total custom security identifiers.
- 15 existing code quality rules.

### Next Step

Step 5.6 - Insecure Cryptography Analysis.
## Step 5.7 - Insecure Configuration and Deserialization

### Components

- ConfigurationAnalyzer
- ConfigurationIssue
- ConfigurationIssueType
- ConfigurationValueResolver
- ImportedSymbolResolver
- DeserializationAnalyzer
- TransportSecurityAnalyzer
- DebugConfigurationAnalyzer
- XMLSecurityAnalyzer
- TemporaryFileAnalyzer
- BaseConfigurationRule

### Security Rules

| Rule ID | Description | CWE |
|---------|-------------|-----|
| SEC-025 | Unsafe Pickle deserialization | CWE-502 |
| SEC-026 | Unsafe YAML deserialization | CWE-502 |
| SEC-027 | Disabled SSL verification | CWE-295 |
| SEC-028 | Application debug mode | CWE-489 |
| SEC-029 | Unsafe XML entity resolution | CWE-611 |
| SEC-030 | Insecure temporary files | CWE-377 |

### Detection Techniques

- Python AST inspection
- Qualified function name resolution
- Import alias resolution
- Assignment tracking
- Boolean configuration resolution
- Recognized unsafe API detection

### Security Considerations

- Repository code is never executed.
- Target repository dependencies are not installed.
- Raw argument values are excluded from findings.
- Findings represent potential security weaknesses.
- Debug configurations may be legitimate in development.

### Known Limitations

- No complete deserialization taint analysis.
- Limited object instance type resolution.
- Limited YAML loader symbol resolution.
- No comprehensive configuration file analysis.
- XML parser defaults are not evaluated.
- No deployment environment verification.
- Potential false positives and false negatives.

### Current Detection Inventory

- 7 secret detection identifiers.
- 23 registered AST security rules.
- 30 total custom security identifiers.
- 15 code quality rules.

### Next Step

Step 5.8 - Bandit Security Scanner Integration.
## Step 5.8 - Bandit Security Scanner Integration

### Components

- BanditRunner
- BanditExecutionResult
- BanditFindingNormalizer
- BanditScanner
- BanditScanResult
- BanditScanStatistics

### Integration Workflow

1. Select available Python repository files.
2. Validate source size and file count.
3. Create an isolated temporary workspace.
4. Write source files using generated filenames.
5. Execute Bandit through a controlled subprocess.
6. Validate JSON output.
7. Normalize security findings.
8. Restore original repository paths.
9. Deduplicate findings.
10. Remove the temporary workspace.

### Security Controls

- Repository code is never intentionally executed.
- Target dependencies are not installed.
- Shell execution is disabled.
- Python isolated mode is enabled.
- Subprocess execution timeout is enforced.
- Repository suppression comments are ignored.
- Most backend environment variables are excluded.
- Raw source snippets and issue text are excluded
  from normalized findings.
- Temporary filenames are generated internally.

### Resource Limits

- Maximum files: 100
- Maximum source file size: 256 KB
- Maximum total source size: 5 MB
- Execution timeout: 60 seconds
- Maximum accepted JSON output: 10 MB
- Maximum findings: 2000

### Known Limitations

- Python isolated mode is not an OS-level sandbox.
- Output size is checked after subprocess execution.
- Temporary source files contain original content.
- Abrupt process termination may prevent cleanup.
- Bandit findings may overlap custom security rules.
- Some Bandit rule descriptions remain generic.
- Bandit findings do not prove exploitability.
- Dependency vulnerabilities are not covered.

### Next Step

Step 5.9 - OSV Dependency Vulnerability Scanning.
## Step 5.9 - OSV Dependency Vulnerability Scanning

### Components

- OSVClient
- OSVPackage
- DependencyVersionResolver
- OSVFindingNormalizer
- DependencySecurityScanner
- DependencySecurityResult
- DependencySecurityStatistics
- DependencyVulnerabilityDetails

### Supported Ecosystems

- PyPI
- npm
- Maven

### Analysis Workflow

1. Discover repository dependencies.
2. Resolve exact declared package versions.
3. Deduplicate package queries.
4. Submit batch queries to OSV.
5. Retrieve vulnerability advisory details.
6. Normalize vulnerability identifiers.
7. Extract candidate fixed versions.
8. Generate dependency security findings.
9. Calculate dependency coverage statistics.

### Security Controls

- Fixed OSV API endpoint.
- HTTPS certificate verification.
- HTTP redirects disabled.
- Request timeouts.
- Scan deadline checks.
- Response size limits.
- Package and advisory count limits.
- Validated package identifiers.
- No repository dependency installation.
- No execution of target repository code.
- Raw advisory descriptions excluded from findings.

### Known Limitations

- Exact declared versions are not necessarily
  installed versions.
- Version ranges are not resolved.
- Transitive dependency coverage is incomplete.
- Lockfile resolution is not implemented.
- Dependency declaration line numbers are unavailable.
- Numerical CVSS calculation is not implemented.
- Fixed versions require compatibility verification.
- OSV availability affects scan completeness.
- Missing vulnerability records do not prove safety.

### Next Step

Step 5.10 - Security Risk Scoring.
## Step 5.11 - Unified Security Analysis API

### Endpoint

POST /api/v1/repositories/security

### Request

{
    "repository_url": "https://github.com/owner/repository",
    "branch": "main"
}

The branch field is optional.

### Components

- CustomASTSecurityAnalyzer
- SecurityCoverageBuilder
- SecurityAnalysisOrchestrator
- RepositorySecurityService
- SecurityPipelineResult
- RepositorySecurityReport

### Workflow

1. Validate the repository request.
2. Retrieve repository metadata and snapshot.
3. Retrieve repository tree and supported files.
4. Build a shared repository context.
5. Execute custom AST security rules.
6. Execute secret detection.
7. Execute Bandit security scanning.
8. Execute OSV dependency vulnerability scanning.
9. Normalize scanner coverage.
10. Deduplicate security findings.
11. Calculate the security assessment.
12. Generate the unified security report.

### Security Controls

- Target repository code is not executed.
- Dependency installation is not required.
- Scanner exceptions are sanitized.
- Scanner failures are isolated.
- Existing scanner resource limits are retained.
- Findings are associated with a repository commit.
- Incomplete analysis produces provisional assessments.
- Secret values are not included in finding evidence.

### Known Limitations

- Security analysis is currently synchronous.
- Scan reports are not persisted in PostgreSQL.
- Background execution is not implemented.
- AST analysis is Python-focused.
- Dependency scanning requires exact versions.
- Cross-scanner deduplication is conservative.
- Scanner-specific reports repeat some finding data.
- Global finding truncation can affect risk scoring.
- Existing rule engine limits are inherited.
- Full API integration testing remains pending.
- Authentication and scan quotas are not implemented.

### Next Step

Step 5.12 - Security Integration Testing and Verification.
