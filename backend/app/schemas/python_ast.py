from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.intelligence import AnalyzerResult


class PythonParseStatus(str, Enum):

    PARSED = "parsed"

    FAILED = "failed"

    SKIPPED = "skipped"


class PythonASTMetrics(BaseModel):

    total_lines: int = Field(ge=0)

    non_empty_lines: int = Field(ge=0)

    blank_lines: int = Field(ge=0)

    source_bytes: int = Field(ge=0)

    total_nodes: int = Field(ge=0)

    max_depth: int = Field(ge=0)

    node_counts: dict[str, int] = Field(
        default_factory=dict
    )


class PythonParseErrorInfo(BaseModel):

    code: str

    message: str

    line_number: int | None = Field(
        default=None,
        ge=1
    )

    column: int | None = Field(
        default=None,
        ge=1
    )


class PythonFileParseResult(BaseModel):

    path: str

    status: PythonParseStatus

    metrics: PythonASTMetrics | None = None

    error: PythonParseErrorInfo | None = None

    skip_reason: str | None = None


class PythonASTStatistics(BaseModel):

    total_python_files: int = Field(ge=0)

    parsed_files: int = Field(ge=0)

    failed_files: int = Field(ge=0)

    skipped_files: int = Field(ge=0)

    total_lines: int = Field(ge=0)

    total_non_empty_lines: int = Field(ge=0)

    total_blank_lines: int = Field(ge=0)

    total_source_bytes: int = Field(ge=0)

    total_ast_nodes: int = Field(ge=0)

    max_ast_depth: int = Field(ge=0)

    node_counts: dict[str, int] = Field(
        default_factory=dict
    )


class PythonASTAnalysisResult(AnalyzerResult):

    files: list[PythonFileParseResult] = Field(
        default_factory=list
    )

    statistics: PythonASTStatistics

    tree_truncated: bool = False

    parsing_limit_reached: bool = False