from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.intelligence import AnalyzerResult


class ParameterKind(str, Enum):

    POSITIONAL_ONLY = "positional_only"

    POSITIONAL_OR_KEYWORD = "positional_or_keyword"

    VAR_POSITIONAL = "var_positional"

    KEYWORD_ONLY = "keyword_only"

    VAR_KEYWORD = "var_keyword"


class FunctionKind(str, Enum):

    FUNCTION = "function"

    METHOD = "method"

    NESTED_FUNCTION = "nested_function"


class ParameterSymbol(BaseModel):

    name: str

    annotation: str | None = None

    kind: ParameterKind

    has_default: bool = False


class FunctionSymbol(BaseModel):

    name: str

    qualified_name: str

    parent_scope: str | None = None

    kind: FunctionKind

    is_async: bool = False

    parameters: list[ParameterSymbol] = Field(
        default_factory=list
    )

    return_annotation: str | None = None

    decorators: list[str] = Field(
        default_factory=list
    )

    has_docstring: bool = False

    line_number: int = Field(ge=1)

    end_line_number: int = Field(ge=1)

    total_lines: int = Field(ge=1)


class ClassSymbol(BaseModel):

    name: str

    qualified_name: str

    parent_scope: str | None = None

    bases: list[str] = Field(
        default_factory=list
    )

    decorators: list[str] = Field(
        default_factory=list
    )

    has_docstring: bool = False

    line_number: int = Field(ge=1)

    end_line_number: int = Field(ge=1)

    total_lines: int = Field(ge=1)


class ImportSymbol(BaseModel):

    module: str | None = None

    imported_name: str | None = None

    alias: str | None = None

    relative_level: int = Field(default=0, ge=0)

    is_from_import: bool = False

    is_star_import: bool = False

    parent_scope: str | None = None

    line_number: int = Field(ge=1)


class PythonFileSymbols(BaseModel):

    path: str

    functions: list[FunctionSymbol] = Field(
        default_factory=list
    )

    classes: list[ClassSymbol] = Field(
        default_factory=list
    )

    imports: list[ImportSymbol] = Field(
        default_factory=list
    )

    has_module_docstring: bool = False

    truncated: bool = False


class PythonSymbolStatistics(BaseModel):

    total_python_files: int = Field(ge=0)

    analyzed_files: int = Field(ge=0)

    skipped_files: int = Field(ge=0)

    total_functions: int = Field(ge=0)

    total_async_functions: int = Field(ge=0)

    total_methods: int = Field(ge=0)

    total_nested_functions: int = Field(ge=0)

    total_classes: int = Field(ge=0)

    total_imports: int = Field(ge=0)

    total_parameters: int = Field(ge=0)

    documented_functions: int = Field(ge=0)

    documented_classes: int = Field(ge=0)

    truncated_files: int = Field(ge=0)


class PythonSymbolAnalysisResult(AnalyzerResult):

    files: list[PythonFileSymbols] = Field(
        default_factory=list
    )

    statistics: PythonSymbolStatistics

    tree_truncated: bool = False