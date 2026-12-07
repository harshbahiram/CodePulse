# CodePulse — Static Code Quality Analysis

## Objective

Identify code quality issues using deterministic
static analysis without executing repository code.

## Supported Language

Python is the initial supported language.

## Architecture

RepositoryContext
    -> Python AST Parser
    -> Static Analysis Rule Engine
    -> Code Quality Rules
    -> Finding Collection
    -> Quality Metrics
    -> Code Quality Report

## Core Components

- Finding
- FindingLocation
- FindingEvidence
- FindingSeverity
- FindingConfidence
- FindingCategory
- FindingType
- RuleMetadata
- RuleContext
- BaseRule
- RuleExecutionResult
- CodeQualityStatistics
- CodeQualityAnalysisResult

## Design Principles

- Reuse existing parsed AST objects.
- Keep individual rules independent.
- Assign unique identifiers to rules.
- Generate deterministic finding fingerprints.
- Separate severity from detection confidence.
- Provide measurable evidence where applicable.
- Provide actionable recommendations.
- Avoid executing untrusted source code.
- Avoid exposing raw source code in findings.
- Report incomplete analysis explicitly.
- Enforce resource limits during rule execution.

## Finding Categories

- Code quality
- Security
- Architecture
- Performance
- Dependency
- Infrastructure

## Severity Levels

- Critical
- High
- Medium
- Low
- Info

## Initial Quality Thresholds

- Cyclomatic complexity: 10
- Cognitive complexity: 15
- Function length: 50 lines
- Function parameters: 5
- Nesting depth: 4
- Return statements: 5
- Class length: 300 lines
- Class methods: 20

Thresholds are configurable starting values.

## Finding Identity

Findings use SHA-256 fingerprints derived from
the rule ID, repository-relative file path,
symbol and source position.

Fingerprints support deduplication within scans.

Moving source code may change its fingerprint.

## Current Implementation

Step 4.1 establishes schemas, rule contracts
and quality policy constants.

Rule registration, execution, resource limit
enforcement and concrete detection rules will
be implemented in subsequent steps.

## Next Step

Step 4.2 — Static Analysis Rule Engine

## Static Analysis Rule Engine

The rule engine executes registered static analysis
rules against previously parsed Python AST objects.

### Components

- RuleRegistry
- RuleConfiguration
- RuleEngine
- RuleEngineResult
- FindingCollector
- CodeQualityAnalyzer

### Rule Registry

The registry manages rule registration, lookup,
removal and deterministic execution ordering.

Duplicate rule identifiers are rejected.

### Rule Configuration

Rules can be enabled or disabled individually.

Unknown rule identifiers and conflicting
configurations are rejected.

### Finding Collection

Findings are deduplicated using deterministic
SHA-256 fingerprints.

Collected findings are sorted by severity,
file path and source position.

### Resource Limits

- Maximum findings per file: 100
- Maximum findings per rule: 500
- Maximum total findings: 5000
- Maximum analyzed Python files: 500
- Maximum rule failure warnings: 200

### Failure Isolation

Individual rule execution failures do not stop
the complete analysis pipeline.

Unexpected exception messages are not returned
directly to the client.

### AST Reuse

CodeQualityAnalyzer supports standalone analysis
and analysis using previously parsed AST objects.

### Current Limitations

- No production quality rules registered yet.
- No code quality API endpoint yet.
- No repository-wide rule interface yet.
- Finding limits restrict collected output but
  do not enforce CPU or memory execution limits.
- Finding truncation does not prioritize severity.
- Analysis is synchronous.
- Process-level isolation remains pending.

### Next Step

Step 4.3 — Cyclomatic and Cognitive Complexity.

## Function and Class Size Analysis

### Implemented Rules

- CQ-003: Excessive function length
- CQ-004: Too many function parameters
- CQ-005: Excessive class length
- CQ-006: Too many class methods

### Reusable Components

- ClassDiscovery
- ClassTarget
- DirectMethodDiscovery
- FunctionSizeCalculator
- FunctionSizeMetrics
- ClassSizeCalculator
- ClassSizeMetrics
- BaseSizeRule
- BaseFunctionSizeRule
- BaseClassSizeRule

### Default Thresholds

- Function length: 50 lines
- Function parameters: 5
- Class length: 300 lines
- Class methods: 20

### Source Line Measurement

Source size is calculated using the inclusive
AST source line span.

Blank lines, comments, docstrings and nested
definitions within that span are included.

Decorators preceding the declaration are excluded.

### Parameter Counting

The calculator includes positional-only,
positional-or-keyword, keyword-only, variable
positional and variable keyword parameters.

Conventional self and cls receiver parameters
are excluded for non-static class methods.

### Class Method Counting

Direct synchronous and asynchronous method
definitions are included.

Inherited methods, nested functions and methods
belonging to nested classes are excluded.

Conditional method definitions are counted
statically, regardless of runtime execution.

### Severity Policy

Low severity is assigned when the configured
threshold is exceeded.

Medium severity is assigned when the measured
value exceeds twice the threshold.

### Default Registry

Six production quality rules are registered:

CQ-001 through CQ-006.

### Known Limitations

- Physical source span is not executable LOC.
- Size thresholds are maintainability heuristics.
- Receiver identification uses naming conventions.
- Decorator aliases are not resolved.
- Dynamic and inherited methods are not counted.
- Shared metric caching remains pending.

### Next Step

Step 4.5 - Code Duplication Detection.
## Dead Code and Unused Import Analysis

### Implemented Rules

- CQ-008: Potentially unused import
- CQ-009: Unreachable code block

### Components

- ImportBinding
- Scope
- ImportUsageResult
- ImportUsageAnalyzer
- UnreachableBlock
- ReachabilityResult
- ReachabilityAnalyzer
- UnusedImportRule
- DeadCodeRule

### Import Usage Analysis

Imported names and aliases are tracked using
Python AST and lexical scope information.

Identifier references, function parameters,
nested scopes and type annotations are considered.

### False Positive Reduction

Conservative exemptions include:

- Package initializer files
- Python stub files
- Future imports
- Explicit re-exports
- Files containing __all__
- Dynamic namespace access
- Wildcard imports
- Comprehensions and lambdas
- Global and nonlocal declarations

### Reachability Analysis

The analyzer detects unreachable statements
following return, raise, break and continue.

Conditional branches are considered terminating
when both the if and else branches terminate.

Consecutive unreachable statements are grouped
into a single finding.

### Severity and Confidence

CQ-008:
- Severity: Low
- Confidence: Medium

CQ-009:
- Severity: Medium
- Confidence: High

### Known Limitations

- Import usage analysis is not flow-sensitive.
- Dynamic import side effects cannot be proven.
- Import reassignment is not fully modeled.
- Conservative exemptions reduce coverage.
- Complete control-flow graphs are not implemented.
- Constant condition analysis is not implemented.
- Unused functions and classes are not detected.
- Cross-file symbol usage is not resolved.

### Default Registry

Nine production rules are registered:
CQ-001 through CQ-009.

### Next Step

Step 4.7 - Code Smells and Anti-Patterns.
## Code Smells and Anti-Patterns

### Implemented Rules

- CQ-010: Excessive nesting depth
- CQ-011: Mutable default argument
- CQ-012: Excessive return statements

### Reusable Components

- ControlFlowMetrics
- ControlFlowVisitor
- ControlFlowCalculator
- MutableDefault
- MutableDefaultAnalyzer
- BaseControlFlowRule
- ExcessiveNestingRule
- MutableDefaultArgumentRule
- ExcessiveReturnRule

### Default Thresholds

- Maximum nesting depth: 4
- Maximum explicit return statements: 5
- Mutable default arguments: 0

### Control-Flow Analysis

Nesting is measured using structural Python AST
control-flow constructs.

Elif branches do not introduce additional nesting.

Nested functions and classes are analyzed
independently.

Return counts include explicit return statements,
including syntactically unreachable returns.

### Mutable Default Detection

Supported expressions include:

- Lists, dictionaries and sets
- List, dictionary and set comprehensions
- Common mutable constructor calls

Positional-only, positional-or-keyword and
keyword-only parameter defaults are supported.

### Severity Policy

- CQ-010: Medium
- CQ-011: Medium
- CQ-012: Low

Literal mutable expressions receive high confidence.
Recognized constructor calls receive medium confidence.

### Known Limitations

- Nesting analysis is structural, not path-sensitive.
- Expression-level nesting is not measured.
- Return counts do not exclude unreachable statements.
- Mutable objects referenced through variables
  are not resolved.
- Constructor aliases and shadowed built-ins
  are not resolved.
- Mutable objects inside immutable containers
  are not detected.
- Intentional shared defaults may generate findings.
- Metric caching remains pending.

### Default Registry

Twelve production quality rules are registered:
CQ-001 through CQ-012.

### Next Step

Step 4.8 - Exception Handling Analysis.
## Exception Handling Analysis

### Implemented Rules

- CQ-013: Bare except clause
- CQ-014: Broad exception handling
- CQ-015: Silently ignored exception

### Components

- ExceptionHandlerInfo
- ExceptionHandlingMetrics
- ExceptionHandlingResult
- ExceptionHandlingAnalyzer
- BaseExceptionRule
- BareExceptRule
- BroadExceptionRule
- SilentExceptionRule

### Detection Strategy

Python AST Try and TryStar nodes are inspected
to discover exception handlers.

Each handler is classified based on its
exception type and body statements.

Nested handlers and asynchronous functions
are supported.

### Broad Exception Types

- Exception
- BaseException
- ExceptionGroup
- BaseExceptionGroup

Exception tuples and explicit builtins-qualified
exception names are supported.

### Silent Exception Handling

Handlers containing only pass statements or
constant expressions are classified as silent.

Handlers containing other statements are not
classified as silent by this rule.

### Severity Policy

- CQ-013: Medium
- CQ-014: Low
- CQ-014 with BaseException or
  BaseExceptionGroup: Medium
- CQ-015: Medium

### Confidence Policy

- Bare exception detection: High
- Broad exception detection: Medium
- Silent exception detection: High

Confidence represents detection of the code
pattern, not proof that it causes a defect.

### False Positive Reduction

Handlers containing only a direct re-raise
are exempt from bare and broad exception rules.

Different rule findings may share a source
location when they represent separate issues.

### Known Limitations

- Exception aliases are not resolved.
- Custom exception inheritance is not resolved.
- Shadowed built-in exception names are not resolved.
- Intentional exception suppression may be reported.
- Exception handling effectiveness is not verified.
- Logging effectiveness is not verified.
- Complete exception control-flow analysis is absent.
- Handler metrics are recalculated for each rule.
- Contextlib suppress calls are not analyzed.

### Default Registry

Fifteen production quality rules are registered:
CQ-001 through CQ-015.

### Next Step

Step 4.9 - Maintainability Metrics and Quality Scoring.
## Maintainability Metrics and Quality Scoring

### Components

- RepositoryQualityMetrics
- QualityDimensionScores
- QualityAssessment
- RepositoryMetricsCalculator
- QualityScoringEngine
- Scoring policy

### Repository Metrics

The analyzer aggregates:

- Total files and physical source lines
- Non-empty and blank lines
- Functions, classes and asynchronous functions
- Cyclomatic and cognitive complexity
- Function length and parameter counts
- Nesting depth and return statements
- Duplicate groups and duplicated lines
- Duplication percentage

### Scoring Version

Version: 1.0.0

### Severity Weights

- Critical: 20
- High: 10
- Medium: 5
- Low: 2
- Info: 0

### Dimension Weights

- Complexity: 25%
- Maintainability: 25%
- Duplication: 20%
- Code hygiene: 15%
- Error handling: 15%

### Normalization

Finding penalties are normalized per 1000
non-empty source lines.

A minimum scoring denominator of 1000 lines
is applied to small repositories.

Duplication is scored using duplicated line
percentage instead of duplicate group counts.

### Quality Grades

- A: 90-100
- B: 80-89.99
- C: 70-79.99
- D: 60-69.99
- E: Below 60

### Assessment Status

- Complete
- Provisional
- Unavailable

Incomplete file coverage, truncated findings
and partial rule execution produce provisional
scores.

Missing, failed or skipped required rules
make the score unavailable.

### Known Limitations

- Scoring weights are heuristic and uncalibrated.
- Scores are not an industry-standard index.
- Small repositories may receive generous scores.
- Non-empty lines include comments and docstrings.
- Finding severity is not equivalent to business impact.
- Findings may overlap across different rules.
- Metrics and duplication analysis are recalculated.
- Coverage is limited to known Python candidates.
- Static quality scoring does not measure security,
  runtime performance or functional correctness.

### Next Step

Step 4.10 - Unified Code Quality API.
## Unified Code Quality API

### Endpoint

POST /api/v1/repositories/quality

### Request

- repository_url: Public GitHub repository URL
- branch: Optional repository branch

### Components

- RepositoryQualityRequest
- RepositoryQualityReport
- RepositoryQualityService
- RepositoryContextService
- CodeQualityAnalyzer

### Response

The report contains:

- Report version and generation timestamp
- Total execution duration
- Repository snapshot and commit SHA
- Repository tree statistics
- Content retrieval statistics
- Static analysis findings
- Individual rule execution results
- Repository quality metrics
- Quality assessment and grade
- Analysis coverage
- Warnings

### Execution Status

- Success
- Partial
- Failed
- Skipped

### Assessment Status

- Complete
- Provisional
- Unavailable

Incomplete repository retrieval and truncated
repository trees produce provisional assessments.

### Error Handling

GitHub retrieval errors use existing exception
handlers.

Internal analyzer errors are sanitized and
returned as failed analysis reports.

### Security

- Repository source code is not executed.
- Raw downloaded source is not returned.
- GitHub credentials are not returned.
- Internal exception messages are not exposed.
- Existing repository retrieval limits apply.

### Known Limitations

- Only Python static analysis is supported.
- Analysis runs synchronously within a request.
- Reports are not persisted in the database.
- Background scan workers are not implemented.
- Scan cancellation is not implemented.
- Authentication and per-user quotas are pending.
- Quality scores use an uncalibrated heuristic.
- Large repositories may receive partial reports.

### Next Step

Step 4.11 - Complete Phase 4 Testing and Verification.