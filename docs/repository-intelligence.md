# Repository Intelligence Engine

## Objective

Transform retrieved repository information into structured
data for downstream static analysis engines.

## Architecture

```mermaid
flowchart TD
    A[Repository Integration] --> B[Repository Context]
    B --> C[Intelligence Orchestrator]

    C --> D[Language Analyzer]
    C --> E[Framework Analyzer]
    C --> F[Dependency Parser]
    C --> G[Structure Classifier]
    C --> H[Entry Point Detector]
    C --> I[Python AST Analyzer]
    C --> J[Symbol Extractor]
    C --> K[Dependency Graph]

    D --> L[Intelligence Report]
    E --> L
    F --> L
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L

    L --> M[Code Quality Engine]
    L --> N[Security Engine]
    L --> O[Architecture Engine]
```

## Core Components

### RepositoryContext

Provides repository snapshot, tree, selected files,
language information and retrieved source content.

Validates repository and commit consistency.

### BaseAnalyzer

Defines the common interface for all analyzers.

Every analyzer implements:

- name
- analyze(context)

### AnalyzerResult

Provides a common result structure containing:

- Analyzer name
- Analysis status
- Warnings
- Optional error message

## Analysis Status

- SUCCESS
- PARTIAL
- FAILED
- SKIPPED

## Design Principles

- Separation of repository retrieval and analysis.
- Modular and independently testable analyzers.
- Commit-pinned source analysis.
- Deterministic results where possible.
- Explicit reporting of incomplete analysis.
- No execution of untrusted repository code.
- No unnecessary external dependencies.
- No transmission of raw source content to AI services
  during repository intelligence analysis.

## Implementation Status

- Repository context: Implemented
- Analyzer interface: Implemented
- Common result schema: Implemented
- Individual analyzers: Planned
- Intelligence orchestration: Planned
- Intelligence API: Planned

## Language and Technology Analyzer

The language analyzer identifies programming languages
and development technologies using repository tree metadata.

### Features

- Extension-based language detection.
- Language file counts and byte distribution.
- Primary language identification.
- Package manager detection.
- Build tool detection.
- Containerization detection.
- CI/CD technology detection.
- Infrastructure technology detection.
- Evidence-based technology identification.
- Deterministic output.
- Truncated tree warnings.

### Design Decisions

Language statistics are calculated using the repository
tree instead of the selected file subset.

Ignored directories are excluded from analysis.

GitHub language statistics are preserved separately.

Source file content is not required for this analyzer.

### Limitations

Technology detection is based on filename evidence.

Language detection does not perform content inspection.

Generated files and ambiguous file extensions may affect
the calculated language distribution.

## Framework Analyzer

The framework analyzer identifies application frameworks
and machine learning frameworks using repository evidence.

### Detection Methods

- Python requirements file inspection.
- pyproject.toml dependency inspection.
- Pipfile dependency inspection.
- package.json dependency inspection.
- Python AST-based import detection.
- Maven Spring Boot dependency detection.
- Framework-specific configuration filenames.

### Evidence Scoring

- Dependency declaration: 60 points.
- Source import: 40 points.
- Configuration file: 30 points.

Each evidence type contributes once per framework.

The maximum confidence score is 100.

### Confidence Levels

- High: 80-100.
- Medium: 50-79.
- Low: 1-49.

Confidence scores are heuristic evidence scores,
not calibrated probabilities.

### Design Principles

- No execution of repository source code.
- Evidence-based framework detection.
- Deterministic output.
- No additional external dependencies.
- Explicit reporting of incomplete analysis.
- Graceful handling of malformed source files.

### Limitations

- Framework declarations do not prove runtime usage.
- JavaScript source import analysis is not implemented.
- Gradle dependency parsing is not implemented.
- Dynamic Python imports may not be detected.
- Detection depends on available repository content.

## Dependency Analyzer

The dependency analyzer extracts declared package
dependencies from supported repository manifests.

### Supported Manifests

- requirements*.txt
- pyproject.toml
- Pipfile
- package.json
- pom.xml

### Supported Ecosystems

- PyPI
- npm
- Maven

### Extracted Information

- Normalized package name
- Declared version constraint
- Package ecosystem
- Dependency scope
- Manifest location
- Dependency group
- Python extras
- Environment markers
- Direct reference indicator

### Analysis Statistics

- Total dependency declarations
- Unique packages
- Ecosystem distribution
- Dependency scope distribution
- Manifest coverage
- Missing and failed manifests

### Design Principles

- No installation of repository dependencies.
- No execution of repository code.
- Standardized Python requirement parsing.
- Preservation of declared version constraints.
- Deterministic dependency inventory.
- Explicit reporting of incomplete analysis.
- Avoid exposing direct dependency URLs.

### Limitations

- Transitive dependency resolution is not implemented.
- Installed package versions are not verified.
- Lockfile parsing is not implemented.
- Maven inherited versions are not resolved.
- Requirements include directives are not resolved.
- Gradle dependency parsing is not implemented.
- Dynamic dependency declarations are not executed.
- Vulnerability detection will be implemented in Phase 5.

## Project Structure Analyzer

The structure analyzer identifies repository organization,
project types, package roots and directory responsibilities.

### Project Types

- Backend application
- Frontend application
- Full-stack application
- Machine learning project
- Library
- Infrastructure project
- Application
- Unknown

### Repository Organization

- Single project
- Multi-project
- Monorepo
- Unknown

### Features

- Manifest-based project root detection.
- Nearest-root file ownership.
- Framework-based project classification.
- Dependency ecosystem identification.
- Directory role classification.
- Recursive directory file counts.
- Workspace evidence detection.
- Structural statistics.
- Test and documentation detection.
- Infrastructure detection.
- Reuse of existing analyzer results.

### Design Principles

- Separate project type from repository organization.
- Use supporting evidence for classifications.
- Avoid duplicate framework and dependency analysis.
- Exclude ignored directories.
- Report incomplete analysis explicitly.
- Never execute repository code.

### Limitations

- Project classification is heuristic.
- Workspace configuration does not prove active monorepo usage.
- Manifest roots may include examples and tooling packages.
- Directory names do not prove architectural responsibilities.
- Framework evidence may originate from development dependencies.
- Missing file content can affect classification.
- Directory statistics represent directories containing
  analyzed regular files.

## Application Entry Point Analyzer

The entry point analyzer identifies potential application
startup locations using static repository inspection.

### Supported Entry Points

- FastAPI application instances
- Flask application instances
- Django WSGI and ASGI applications
- Django management invocations
- Python main guards
- Python CLI declarations
- Streamlit applications
- React rendering patterns
- Node.js package entry declarations
- npm startup scripts
- Docker CMD and ENTRYPOINT instructions
- Conventional startup filenames

### Features

- Python AST-based inspection.
- Import alias resolution.
- Manifest-based entry point detection.
- Confidence classification.
- Source line identification.
- Content verification indicators.
- Deterministic result ordering.
- Duplicate detection.
- Analysis coverage statistics.
- AST processing and output limits.

### Security Principles

- Never execute repository source code.
- Never execute startup commands.
- Never install repository dependencies.
- Avoid returning raw shell commands.
- Exclude ignored and test directories.

### Limitations

- JavaScript detection is pattern-based.
- Dynamic application factories are not fully supported.
- Python import resolution is preliminary.
- Declared startup targets are not resolved or executed.
- Docker build stage semantics are not resolved.
- Conventional filenames provide low-confidence evidence.
- Missing source content can reduce detection coverage.
- Full AST parsing infrastructure will be implemented
  in Step 3.7.

## Python AST Parsing Engine

The Python AST parsing engine provides reusable static
source code parsing for downstream analysis modules.

### Components

- PythonASTParser
- ParsedPythonFile
- PythonASTAnalyzer
- PythonASTMetrics
- PythonASTAnalysisResult

### Supported Features

- Python source and stub file parsing.
- AST node classification.
- AST node counting.
- AST depth calculation.
- Source line statistics.
- Syntax error location reporting.
- Repository-level metric aggregation.
- Reusable in-memory AST objects.
- Deterministic analysis reports.
- Graceful handling of parsing failures.

### Resource Limits

- Maximum source size: 256 KiB.
- Maximum AST nodes per file: 50,000.
- Maximum AST depth: 200.
- Maximum repository parsing attempts: 500.

### Security Principles

- Never execute repository source code.
- Never import repository modules.
- Never install repository dependencies.
- Do not expose raw source in parser error messages.
- Apply source size limits before parsing.
- Apply AST processing limits during traversal.

### Design Decisions

- Separate parsing from analysis.
- Use iterative AST traversal.
- Keep raw AST objects internal.
- Reuse parsed trees across downstream analyzers.
- Include test files in general AST analysis.
- Report unavailable source files explicitly.

### Limitations

- Parsing uses the installed Python grammar.
- AST parsing does not guarantee runtime correctness.
- AST depth is not cyclomatic complexity.
- Non-empty lines include comments and docstrings.
- AST limits are applied after initial AST creation.
- Production analysis requires worker-level isolation.
- Shared AST integration with existing analyzers is pending.

## Python Symbol Extraction

The Python symbol extraction engine converts parsed
AST objects into structured source code metadata.

### Components

- PythonSymbolExtractor
- PythonSymbolAnalyzer
- FunctionSymbol
- ClassSymbol
- ImportSymbol
- ParameterSymbol
- PythonSymbolAnalysisResult

### Supported Features

- Function and asynchronous function extraction.
- Class and method extraction.
- Nested function and class detection.
- Scope-qualified symbol names.
- All five Python parameter categories.
- Parameter and return annotations.
- Default parameter availability.
- Decorator identification.
- Class inheritance expressions.
- Absolute and relative imports.
- Import aliases and wildcard imports.
- Source location and length statistics.
- Docstring availability.
- Repository-level symbol aggregation.

### Design Decisions

- Reuse the existing Python AST parsing engine.
- Use scope-aware AST traversal.
- Separate extraction from repository analysis.
- Preserve relative import levels.
- Produce deterministic structured results.
- Apply symbol and scope processing limits.

### Security Principles

- Never execute repository source code.
- Never evaluate annotations.
- Never execute decorators.
- Avoid returning default parameter values.
- Avoid returning raw docstrings.
- Avoid returning decorator argument literals.

### Limitations

- Static declarations do not prove runtime execution.
- Dynamic imports are not resolved.
- Import targets are not resolved to repository files.
- Symbol names are not globally unique identifiers.
- Annotation representations are intentionally limited.
- Function length is not a complexity measurement.
- Lambda expressions are not extracted as named functions.
- Full semantic name and scope resolution is pending.

Internal import resolution and dependency graph
construction will be implemented in Step 3.9.

## Internal Dependency Graph

The internal dependency graph analyzer identifies
static import relationships between Python modules.

### Components

- PythonModuleResolver
- DependencyGraphAnalyzer
- ModuleNode
- DependencyEdge
- ImportResolution
- CircularDependency
- DependencyGraphAnalysisResult

### Supported Features

- Python module indexing.
- Common source root detection.
- Absolute import resolution.
- Relative import resolution.
- Standard library classification.
- Potential external dependency classification.
- Ambiguous and unresolved import reporting.
- Directed dependency graph construction.
- Duplicate edge aggregation.
- Incoming and outgoing dependency counts.
- Module coupling statistics.
- Circular dependency group detection.
- Isolated module detection.
- Reuse of existing symbol analysis results.

### Graph Algorithm

Kosaraju's algorithm identifies strongly connected
components using iterative depth-first traversal.

Time complexity: O(V + E), excluding sorting.

### Resource Limits

- Maximum graph nodes: 10,000.
- Maximum graph edges: 50,000.
- Maximum import resolutions: 100,000.

### Security Principles

- Never execute repository source code.
- Never import repository modules.
- Never install repository dependencies.
- Resolve imports using static repository metadata.
- Apply graph processing limits.

### Limitations

- Source root detection is heuristic.
- Dynamic imports are not resolved.
- Runtime sys.path modifications are not evaluated.
- Package re-exports are not semantically resolved.
- External classification does not prove installation.
- Conditional imports may produce potential cycles.
- Circular groups are not individual cycle paths.
- Incomplete source coverage can hide dependencies.
- Isolated modules are not necessarily unused.
- Package initialization side effects are not modeled.
- Stub and implementation files may produce ambiguity.

## Repository Intelligence API

The repository intelligence API combines all eight
repository intelligence analyzers into a unified
analysis pipeline.

### Endpoint

POST /api/v1/repositories/intelligence

### Request

- repository_url: Public GitHub repository URL.
- branch: Optional repository branch.

### Components

- RepositoryContextService
- IntelligenceOrchestrator
- RepositoryIntelligenceService
- RepositoryIntelligenceReport
- IntelligenceAnalyzerReports
- ContentRetrievalStatistics
- IntelligenceSummary

### Execution Pipeline

1. Validate repository URL.
2. Retrieve repository snapshot.
3. Retrieve commit-pinned repository tree.
4. Apply file filtering policy.
5. Prioritize and retrieve verified file contents.
6. Construct shared RepositoryContext.
7. Execute independent intelligence analyzers.
8. Parse Python source into AST objects.
9. Extract Python symbols.
10. Construct internal dependency graph.
11. Aggregate analyzer results.
12. Return unified intelligence report.

### Design Principles

- Shared repository context.
- Commit-pinned file retrieval.
- Bounded file download attempts.
- Reusable Python AST objects.
- Reusable Python symbol reports.
- Analyzer failure isolation.
- Partial analysis support.
- Sanitized error messages.
- Structured and versioned API reports.

### Resource Limits

- Maximum content download attempts: 100.
- Maximum attempted file bytes: 5 MiB.
- Maximum per-file size: existing file policy.

### Limitations

- Analysis runs synchronously.
- Reports are not persisted in the database.
- No background job processing.
- No application-level request rate limiting.
- Large repositories may produce partial reports.
- GitHub language statistics are not commit-pinned.
- Framework parsing is not fully consolidated.
- Static analysis does not prove runtime behavior.
- Full code quality and security analysis are pending.

### Future Improvements

- Background analysis jobs.
- Scan history and persistence.
- Shared manifest parsing.
- Shared AST usage across all analyzers.
- Progress reporting.
- Report caching.
- Code quality and security analysis.

## Analyzer Result Reuse

The orchestrator reuses dependency analysis results
during framework detection.

Framework and dependency reports are passed directly
to the structure analyzer.

Python AST objects are reused during symbol extraction,
and extracted import symbols are reused during
dependency graph construction.

Standalone analyzer execution remains supported.

Full AST consolidation across framework and entry
point detection remains a future improvement.