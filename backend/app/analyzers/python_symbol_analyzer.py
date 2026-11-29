from app.analyzers.base import BaseAnalyzer

from app.analyzers.python_ast_analyzer import (
    PythonASTAnalyzer
)

from app.parsers.python_parser import (
    ParsedPythonFile
)

from app.parsers.symbol_extractor import (
    PythonSymbolExtractor
)

from app.schemas.python_ast import (
    PythonASTAnalysisResult
)

from app.schemas.intelligence import (
    RepositoryContext,
    AnalysisStatus,
    AnalysisWarning
)

from app.schemas.python_symbols import (
    FunctionKind,
    PythonFileSymbols,
    PythonSymbolStatistics,
    PythonSymbolAnalysisResult
)


class PythonSymbolAnalyzer(
    BaseAnalyzer[PythonSymbolAnalysisResult]
):

    def __init__(self):

        self.ast_analyzer = PythonASTAnalyzer()

    @property
    def name(self) -> str:

        return "python_symbol_analyzer"

    def _calculate_statistics(
        self,
        files: list[PythonFileSymbols],
        total_python_files: int
    ) -> PythonSymbolStatistics:

        functions = [
            function
            for file in files
            for function in file.functions
        ]

        classes = [
            symbol
            for file in files
            for symbol in file.classes
        ]

        return PythonSymbolStatistics(
            total_python_files=total_python_files,

            analyzed_files=len(files),

            skipped_files=(
                total_python_files - len(files)
            ),

            total_functions=len(functions),

            total_async_functions=sum(
                function.is_async
                for function in functions
            ),

            total_methods=sum(
                function.kind == FunctionKind.METHOD
                for function in functions
            ),

            total_nested_functions=sum(
                function.kind
                == FunctionKind.NESTED_FUNCTION
                for function in functions
            ),

            total_classes=len(classes),

            total_imports=sum(
                len(file.imports)
                for file in files
            ),

            total_parameters=sum(
                len(function.parameters)
                for function in functions
            ),

            documented_functions=sum(
                function.has_docstring
                for function in functions
            ),

            documented_classes=sum(
                symbol.has_docstring
                for symbol in classes
            ),

            truncated_files=sum(
                file.truncated
                for file in files
            )
        )

    def analyze_parsed(
        self,
        ast_report: PythonASTAnalysisResult,
        parsed_files: dict[str, ParsedPythonFile]
    ) -> PythonSymbolAnalysisResult:

        files = []

        warnings = list(ast_report.warnings)

        extractor = PythonSymbolExtractor()

        for path, parsed in sorted(
            parsed_files.items()
        ):

            try:

                symbols = extractor.extract(
                    parsed
                )

                files.append(symbols)

                if symbols.truncated:

                    warnings.append(
                        AnalysisWarning(
                            code="SYMBOL_LIMIT_REACHED",

                            message=(
                                "Symbol extraction limit reached"
                            ),

                            file_path=path
                        )
                    )

            except RecursionError:

                warnings.append(
                    AnalysisWarning(
                        code="SYMBOL_EXTRACTION_ERROR",

                        message=(
                            "Symbol traversal recursion limit exceeded"
                        ),

                        file_path=path
                    )
                )

        statistics = self._calculate_statistics(
            files,

            ast_report.statistics.total_python_files
        )

        return PythonSymbolAnalysisResult(
            analyzer_name=self.name,

            status=(
                AnalysisStatus.PARTIAL
                if (
                    warnings
                    or ast_report.status
                    != AnalysisStatus.SUCCESS
                    or statistics.skipped_files
                )
                else AnalysisStatus.SUCCESS
            ),

            warnings=warnings,

            files=files,

            statistics=statistics,

            tree_truncated=ast_report.tree_truncated
        )    

    def analyze(
        self,
        context: RepositoryContext
    ) -> PythonSymbolAnalysisResult:

        ast_report, parsed_files = (
            self.ast_analyzer.analyze_with_trees(
                context
            )
        )

        return self.analyze_parsed(
            ast_report,
            parsed_files
        )
