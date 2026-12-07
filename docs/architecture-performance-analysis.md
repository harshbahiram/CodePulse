# CodePulse - Architecture and Performance Analysis

The released worker runs seven architecture and 23 performance checks against a shared commit-bound context. Each category has its own score and coverage status. The report UI shows classifiable layers, module coupling and cohesion, dependency cycles, bounded graph views and static performance dimensions. The sections below record the individual implementation steps. See the [project summary](project-summary.md) for the complete release inventory.

## Repository API

`POST /api/v1/repositories/performance` accepts `{"repository_url":"https://github.com/example/project","branch":"main"}`. The report includes the commit, retrieval coverage, duration, rule findings and a confidence-weighted assessment. A partial scan with no weighted findings has a null score. A complete scan starts at 100 and deducts the sum of severity weights multiplied by confidence, once per fingerprint.

`POST /api/v1/repositories/architecture` accepts the same fields and an optional `layer_policy_enabled` boolean. The project-specific layer policy defaults to disabled. Enable it for repositories that follow the layered architecture. The response includes layers, graph edges with import lines, module metrics, dependency cycles, violations and the assessment. Both endpoints are documented in the generated FastAPI OpenAPI schema.

Step 6.10 adds PERF-018 through PERF-023 for synchronous sleep, HTTP, subprocess, file, database and other wait operations in coroutines. Evidence identifies the recognized operation and location. The scanner distinguishes passing a callable to a worker from executing it while constructing the worker's arguments. Dynamic dispatch, application-specific wrappers and indirect callback execution can escape detection.

## Objective

Identify architectural weaknesses and potential
performance bottlenecks using static analysis.

## Architecture Analysis

The architecture engine will analyze:

- Application layers
- Dependency direction
- Architectural violations
- Module coupling
- Module cohesion
- Circular dependencies
- Excessive module complexity

## Performance Analysis

The performance engine will analyze:

- Nested loops
- Repeated computations
- Inefficient data structures
- Database queries inside loops
- Potential N+1 query patterns
- Resource management
- Blocking asynchronous operations
- Potential memory inefficiencies

## Step 6.1 - Foundation

Implemented:

- Architecture and performance finding categories
- Architecture and performance finding types
- Application layer schemas
- Architecture metric schemas
- Performance metric schemas
- Analysis result schemas
- Base rule classes
- Independent rule registries
- Resource limit policies
- Foundation tests

## Rule Naming Convention

Architecture rules:

ARCH-001, ARCH-002, ARCH-003

Performance rules:

PERF-001, PERF-002, PERF-003

## Architecture Metrics

Afferent coupling:
Number of modules depending on a module.

Efferent coupling:
Number of modules a module depends on.

Instability:

I = Ce / (Ca + Ce)

Instability is undefined when both counts are zero.

Cohesion:
A measure of related responsibilities within a module.

The specific cohesion metric will be implemented
during Step 6.4.

## Design Principles

- Reuse existing repository context.
- Reuse Python AST infrastructure.
- Reuse the dependency graph.
- Preserve common finding schemas.
- Never execute target repository code.
- Avoid exposing repository secrets.
- Use deterministic analysis where possible.
- Report incomplete analysis coverage.

## Limitations

- Static analysis cannot measure real execution time.
- Complexity estimates are heuristic.
- Layer names do not prove architectural responsibilities.
- Dependency policies must account for architecture style.
- Resource limit constants require enforcement by analyzers.
- Runtime profiling is not part of the current MVP.

## Next Step

## Step 6.2 - Application Layer Discovery

### Implemented Components

- Module name resolution
- Directory-based layer detection
- Filename-based layer detection
- Framework import detection
- Class naming detection
- HTTP route decorator detection
- Evidence deduplication
- Layer confidence scoring
- Repository-level classification
- Classification coverage statistics
- Resource limit handling
- AST reuse

### Evidence Weights

| Evidence | Weight |
|----------|--------|
| Directory | 4 |
| Filename | 3 |
| Import | 1 |
| Class | 3 |
| Decorator | 4 |

### Classification Policy

Minimum classification score: 3

High confidence score: 7

Minimum margin between competing layers: 2

Repeated evidence of the same strategy does not
increase a layer's score.

Explicit test paths and filenames take precedence
over production layer evidence.

Ambiguous modules are classified as unknown.

### Supported Layers

- Presentation
- Application
- Domain
- Data access
- Infrastructure
- Configuration
- Shared
- Test
- Unknown

### Limitations

- Layer classification is heuristic.
- Module names are derived from repository paths.
- Source roots and namespace packages are not fully resolved.
- Class names do not guarantee architectural responsibilities.
- Route decorator detection does not perform full type inference.
- Unknown layers are not architectural violations.
- Runtime behavior is not inspected.

### Next Step

## Step 6.3 - Architectural Dependency Violations

### Implemented Components

- Normalized internal dependency edge schema
- Dependency classification indexing
- Dependency direction evaluation
- Duplicate dependency elimination
- Confidence propagation
- Architecture violation rule ARCH-001
- Severity classification
- Dependency coverage statistics
- Finding and analysis limits
- Explicit architecture policy activation

### Rule ARCH-001

Detects dependencies that violate the selected
layered architecture policy.

Domain-layer violations are classified as high
severity. Other restricted dependencies are
classified as medium severity.

### Analysis Policy

The layered architecture policy is disabled by default.

Unknown layers, test modules, missing classifications,
self dependencies and low-confidence classifications
are excluded from violation evaluation.

Multiple imports between the same source and target
modules produce a single dependency evaluation.

### Limitations

- Layer classifications are heuristic.
- Dependency restrictions are architecture-specific.
- Only supplied resolved internal edges are evaluated.
- Dynamic imports may not be represented.
- Dependency direction does not establish runtime behavior.
- Input normalization requires the existing graph adapter.
- Dependency limits currently apply after deduplication.

### Next Step

## Step 6.4 - Module Coupling and Cohesion

### Implemented Components

- Afferent coupling calculation
- Efferent coupling calculation
- Module instability calculation
- Function relationship discovery
- Module cohesion estimation
- Shared module variable detection
- Internal function call detection
- God module signal detection
- Repository-level module metrics
- Resource limits and coverage reporting
- AST reuse

### Architecture Rules

| Rule | Description | Severity |
|------|-------------|----------|
| ARCH-002 | High outgoing coupling | Medium |
| ARCH-003 | High incoming coupling | Low |
| ARCH-004 | Low estimated cohesion | Medium |
| ARCH-005 | Potential god module | High |

### Coupling Metrics

Afferent coupling measures unique incoming internal
module dependencies.

Efferent coupling measures unique outgoing internal
module dependencies.

Instability = Ce / (Ca + Ce)

Instability is undefined for isolated modules.

### Cohesion Metrics

Cohesion is estimated using relationships between
top-level Python functions.

Functions are related when they share module-level
variables, directly call one another, or call common
module-level functions.

Cohesion = Related function pairs / Total function pairs

### God Module Detection

A module must satisfy at least three complexity signals:

- 500 or more lines
- 20 or more function definitions
- 8 or more class definitions
- 10 or more outgoing internal dependencies
- Low estimated cohesion

### Limitations

- Cohesion is a custom heuristic, not standard LCOM.
- Class-level cohesion is not measured.
- Independent pure functions may be logically cohesive.
- Dynamic calls and complete scope resolution are unsupported.
- Coupling depends on dependency graph completeness.
- High incoming coupling is not necessarily a defect.
- God module findings require manual review.
- Dependency graph adapter integration remains pending.
- Overlapping findings require consideration during scoring.

### Next Step

## Step 6.5 - Circular Dependency Analysis

### Implemented Components

- Directed dependency graph construction
- Reverse dependency graph construction
- Iterative depth-first search
- Kosaraju strongly connected component detection
- Direct circular dependency classification
- Multi-module circular dependency classification
- Deterministic component identifiers
- Duplicate dependency elimination
- Circular dependency evidence collection
- Resource limits and coverage reporting

### Architecture Rules

| Rule | Description | Severity |
|------|-------------|----------|
| ARCH-006 | Direct circular dependency | Medium |
| ARCH-007 | Multi-module circular dependency | High |

### Detection Strategy

Circular dependencies are detected using strongly
connected components in the internal dependency graph.

Each circular component produces one architecture
finding, preventing duplicate findings for overlapping
dependency cycles.

Components containing two modules are classified as
direct circular dependencies.

Components containing three or more modules are
classified as multi-module circular dependencies.

### Complexity

The SCC algorithm has O(V + E) time complexity,
excluding deterministic sorting overhead.

Iterative graph traversal avoids Python recursion
depth limitations.

### Limitations

- Analysis depends on resolved internal dependencies.
- Dynamic imports may not be represented.
- Static dependency cycles do not necessarily cause
  runtime import failures.
- Component evidence may be truncated.
- Individual simple cycles are not enumerated.
- Graph resource limits can hide additional cycles.
- Existing Phase 3 SCC implementation should be
  consolidated during architecture orchestration.
- Dependency graph adapter integration remains pending.

### Next Step

## Step 6.6 - Performance Analysis Foundation

### Implemented Components

- Centralized performance analysis policies
- Performance finding types
- Performance dimensions
- Performance impact classification
- Complexity estimation metadata
- Base performance rule
- Performance rule registry
- Performance analysis engine integration
- AST reuse
- Resource limits
- File exclusion policies
- Finding statistics
- Coverage and failure reporting

### Supported Performance Dimensions

1. Algorithmic complexity
2. Database performance
3. Memory management
4. Resource management
5. Asynchronous performance
6. Redundant computation

### Design Principles

- Never execute repository source code.
- Reuse the existing Python AST parser.
- Reuse the existing rule execution engine.
- Keep performance rules independently extensible.
- Generate deterministic findings.
- Distinguish incomplete analysis from successful analysis.
- Require runtime verification for performance estimates.

### Limitations

- No actual performance detection rules are registered yet.
- Complexity estimates are static heuristics.
- Runtime execution time and memory usage are not measured.
- Dynamic behavior cannot be fully resolved.
- Existing rule engine limits remain applicable.
- Dedicated performance rule limits require configuration
  integration.
- Performance scoring and API integration remain pending.

### Next Step

## Step 6.7 - Algorithmic Complexity Analysis

### Implemented Components

- Algorithmic AST analysis engine
- Variable loop depth tracking
- Constant-size loop recognition
- Collection type inference
- Built-in function shadowing detection
- Function scope isolation
- Comprehension analysis
- Pattern deduplication
- Deterministic finding generation

### Performance Rules

| Rule | Description | Severity |
|------|-------------|----------|
| PERF-001 | Potentially inefficient nested loops | Medium |
| PERF-002 | Excessive loop nesting | High |
| PERF-003 | Repeated linear membership search | Medium |
| PERF-004 | Sorting inside a loop | Medium |
| PERF-005 | Repeated collection operation | Medium |
| PERF-006 | Repeated string concatenation | Low |

### Detection Strategy

The algorithmic analysis engine traverses Python ASTs
without executing repository code.

It identifies potentially inefficient iteration,
collection operations, sorting and string construction.

Small constant-size loops are excluded from variable
loop nesting calculations.

### Limitations

- Exact algorithmic complexity is not guaranteed.
- Collection type inference is heuristic.
- Loop invariance is not proven.
- Dynamic function resolution is limited.
- Runtime performance is not measured.
- Built-in shadowing detection is conservative.
- Large constant-size loops may produce false positives.
- Each registered rule currently traverses the AST
  independently.
- Pattern limit failures are handled by the rule engine.

### Future Improvements

- Shared algorithmic analysis results across rules.
- Scope-aware name resolution.
- Loop invariance analysis.
- More advanced control-flow and data-flow analysis.
- Runtime profiling in a separately controlled environment.

### Next Step

## Step 6.8 - Database Performance Detection

### Implemented Components

- Database operation discovery
- Database receiver identification
- Database import recognition
- Static SQL operation classification
- Loop-aware database analysis
- Result-size bound recognition
- Database performance finding generation
- Performance registry integration

### Database Performance Rules

| Rule | Description | Severity |
|------|-------------|----------|
| PERF-007 | Potential N+1 queries | High |
| PERF-008 | Database writes inside loops | Medium |
| PERF-009 | Repeated transaction commits | High |
| PERF-010 | Potentially unbounded retrieval | Medium |
| PERF-011 | Individual database inserts | Medium |

### Supported Interfaces

- SQLAlchemy
- Django ORM
- SQLite
- psycopg and psycopg2
- Common Python database sessions and cursors

### Security and Safety

- Target repository code is never executed.
- Target databases are never accessed.
- SQL statements are never executed.
- Raw SQL contents are excluded from finding evidence.

### Limitations

- Database receiver identification is heuristic.
- Dynamic SQL is not classified.
- Lazy ORM relationship loading is not detected.
- Query counts are not measured.
- Database indexes and execution plans are not inspected.
- Transaction requirements cannot be inferred.
- ORM batching may already optimize individual inserts.
- Query bounds stored in separate variables may be missed.
- Some ORM methods do not immediately execute queries.
- Repeated AST traversal remains an optimization opportunity.

### Future Improvements

- Framework-aware database operation resolution.
- SQLAlchemy expression analysis.
- Django lazy relationship detection.
- Query variable and alias tracking.
- Shared database analysis results across rules.
- Optional database execution-plan analysis in a
  separately authorized environment.

### Next Step

## Step 6.9 - Resource and Memory Analysis

### Implemented Components

- Resource factory recognition
- Import alias resolution
- Resource ownership tracking
- Explicit cleanup detection
- Context manager recognition
- Conditional cleanup analysis
- Collection allocation estimation
- Redundant collection construction detection
- Unbounded file read detection
- Performance registry integration

### Resource Performance Rules

| Rule | Description | Severity |
|------|-------------|----------|
| PERF-012 | Potentially unclosed file | Medium |
| PERF-013 | Potentially unclosed database connection | High |
| PERF-014 | Unmanaged HTTP client | Medium |
| PERF-015 | Excessive memory allocation | Medium |
| PERF-016 | Redundant collection construction | Low |
| PERF-017 | Unbounded file read | Medium |

### Supported Resource Interfaces

- Python built-in open
- io.open
- SQLite
- psycopg and psycopg2
- asyncpg
- aiosqlite
- PyMySQL
- MySQL Connector
- Requests
- HTTPX
- aiohttp

### Safety

- Repository source is never executed.
- Target files are never opened.
- Target databases are never accessed.
- Target HTTP requests are never executed.
- Resource constructor arguments are excluded
  from finding evidence.

### Testing

- Positive detection tests
- Negative detection tests
- Context manager tests
- Conditional cleanup tests
- Import alias tests
- Async resource tests
- Allocation boundary tests
- Deterministic finding tests
- Sensitive argument protection tests
- Algorithmic and database regression tests

### Limitations

- Resource ownership analysis is heuristic.
- Complete control-flow analysis is not implemented.
- Resource aliases and object attributes are not
  fully tracked.
- Cleanup through external functions may be missed.
- Exception paths are not fully modeled.
- Framework lifecycle cleanup may produce
  false positives.
- Context manager behavior varies by library.
- Memory consumption is not measured at runtime.
- Dynamic allocation sizes are not inferred.
- Each resource rule repeats AST analysis.

### Next Step
