import logging

from app.analyzers.language_analyzer import (
    LanguageAnalyzer
)

from app.analyzers.framework_analyzer import (
    FrameworkAnalyzer
)

from app.analyzers.dependency_analyzer import (
    DependencyAnalyzer
)

from app.analyzers.structure_analyzer import (
    StructureAnalyzer
)

from app.analyzers.entry_point_analyzer import (
    EntryPointAnalyzer
)

from app.analyzers.python_ast_analyzer import (
    PythonASTAnalyzer
)

from app.analyzers.python_symbol_analyzer import (
    PythonSymbolAnalyzer
)

from app.analyzers.dependency_graph_analyzer import (
    DependencyGraphAnalyzer
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalyzerResult,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.intelligence_report import (
    IntelligenceAnalyzerReports
)


logger = logging.getLogger(__name__)

class IntelligenceOrchestrator:

    def __init__(self):

        self.language_analyzer = LanguageAnalyzer()

        self.framework_analyzer = FrameworkAnalyzer()

        self.dependency_analyzer = DependencyAnalyzer()

        self.structure_analyzer = StructureAnalyzer()

        self.entry_point_analyzer = EntryPointAnalyzer()

        self.ast_analyzer = PythonASTAnalyzer()

        self.symbol_analyzer = PythonSymbolAnalyzer()

        self.graph_analyzer = DependencyGraphAnalyzer()

    def _failed_result(
        self,
        analyzer_name: str
    ) -> AnalyzerResult:

        return AnalyzerResult(
            analyzer_name=analyzer_name,

            status=AnalysisStatus.FAILED,

            error_message="Analyzer execution failed",

            warnings=[
                AnalysisWarning(
                    code="ANALYZER_EXECUTION_FAILED",
                    message=(
                        "An unexpected analyzer "
                        "error occurred"
                    )
                )
            ]
        )

    def _skipped_result(
        self,
        analyzer_name: str,
        reason: str
    ) -> AnalyzerResult:

        return AnalyzerResult(
            analyzer_name=analyzer_name,

            status=AnalysisStatus.SKIPPED,

            warnings=[
                AnalysisWarning(
                    code="ANALYZER_SKIPPED",
                    message=reason
                )
            ]
        )

    def _run_safely(
        self,
        analyzer,
        operation
    ) -> AnalyzerResult:

        try:

            return operation()

        except Exception as exc:

            logger.error(
                "Analyzer %s failed: %s",
                analyzer.name,
                type(exc).__name__
            )

            return self._failed_result(
                analyzer.name
            )

    def analyze(
        self,
        context: RepositoryContext,
        *,
        parsed=None,
    ) -> IntelligenceAnalyzerReports:

        language = self._run_safely(
            self.language_analyzer,
            lambda: self.language_analyzer.analyze(
                context
            )
        )

        dependency = self._run_safely(
            self.dependency_analyzer,
            lambda: self.dependency_analyzer.analyze(
                context
            )
        )

        if dependency.status in {
            AnalysisStatus.FAILED,
            AnalysisStatus.SKIPPED
        }:

            framework = self._run_safely(
                self.framework_analyzer,
                lambda: self.framework_analyzer.analyze(
                    context
                )
            )

        else:

            framework = self._run_safely(
                self.framework_analyzer,
                lambda: self.framework_analyzer.analyze(
                    context,
                    dependency_result=dependency
                )
            )

        if (
            framework.status in {
                AnalysisStatus.FAILED,
                AnalysisStatus.SKIPPED
            }
            or dependency.status in {
                AnalysisStatus.FAILED,
                AnalysisStatus.SKIPPED
            }
        ):

            structure = self._skipped_result(
                self.structure_analyzer.name,
                "Required framework or dependency analysis unavailable"
            )

        else:

            structure = self._run_safely(
                self.structure_analyzer,
                lambda: self.structure_analyzer.analyze(
                    context,
                    framework_result=framework,
                    dependency_result=dependency
                )
            )

        entry_point = self._run_safely(
            self.entry_point_analyzer,
            lambda: self.entry_point_analyzer.analyze(
                context
            )
        )

        try:

            ast_report, parsed_files = (
                parsed if parsed is not None else self.ast_analyzer.analyze_with_trees(context)
            )

        except Exception as exc:

            logger.error(
                "AST analysis failed: %s",
                type(exc).__name__
            )

            ast_report = self._failed_result(
                self.ast_analyzer.name
            )

            parsed_files = {}

        if ast_report.status in {
            AnalysisStatus.FAILED,
            AnalysisStatus.SKIPPED
        }:

            symbol_report = self._skipped_result(
                self.symbol_analyzer.name,
                "Python AST analysis unavailable"
            )

        else:

            symbol_report = self._run_safely(
                self.symbol_analyzer,
                lambda: self.symbol_analyzer.analyze_parsed(
                    ast_report,
                    parsed_files
                )
            )

        if symbol_report.status in {
            AnalysisStatus.FAILED,
            AnalysisStatus.SKIPPED
        }:

            graph_report = self._skipped_result(
                self.graph_analyzer.name,
                "Python symbol analysis unavailable"
            )

        else:

            graph_report = self._run_safely(
                self.graph_analyzer,
                lambda: self.graph_analyzer.analyze_symbols(
                    context,
                    symbol_report
                )
            )

        return IntelligenceAnalyzerReports(
            language=language,
            framework=framework,
            dependency=dependency,
            structure=structure,
            entry_point=entry_point,
            python_ast=ast_report,
            python_symbols=symbol_report,
            dependency_graph=graph_report
        )
