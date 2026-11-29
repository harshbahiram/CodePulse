from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.intelligence import AnalyzerResult


class ImportCategory(str, Enum):

    INTERNAL = "internal"

    STANDARD_LIBRARY = "standard_library"

    EXTERNAL = "external"

    UNRESOLVED = "unresolved"

    AMBIGUOUS = "ambiguous"


class ModuleNode(BaseModel):

    path: str

    module_name: str

    aliases: list[str] = Field(
        default_factory=list
    )

    is_package: bool = False

    analyzed: bool = False

    incoming_count: int = Field(default=0, ge=0)

    outgoing_count: int = Field(default=0, ge=0)


class ImportResolution(BaseModel):

    source_path: str

    module: str | None = None

    imported_name: str | None = None

    relative_level: int = Field(default=0, ge=0)

    line_number: int = Field(ge=1)

    category: ImportCategory

    target_path: str | None = None

    candidates: list[str] = Field(
        default_factory=list
    )


class DependencyEdge(BaseModel):

    source_path: str

    target_path: str

    import_count: int = Field(ge=1)

    line_numbers: list[int] = Field(
        default_factory=list
    )


class CircularDependency(BaseModel):

    modules: list[str] = Field(
        min_length=1
    )


class DependencyGraphStatistics(BaseModel):

    total_nodes: int = Field(ge=0)

    analyzed_nodes: int = Field(ge=0)

    total_edges: int = Field(ge=0)

    total_imports: int = Field(ge=0)

    internal_imports: int = Field(ge=0)

    standard_library_imports: int = Field(ge=0)

    external_imports: int = Field(ge=0)

    unresolved_imports: int = Field(ge=0)

    ambiguous_imports: int = Field(ge=0)

    circular_groups: int = Field(ge=0)

    isolated_nodes: int = Field(ge=0)

    average_outgoing_degree: float = Field(ge=0)

    max_incoming_degree: int = Field(ge=0)

    max_outgoing_degree: int = Field(ge=0)


class DependencyGraphAnalysisResult(AnalyzerResult):

    nodes: list[ModuleNode] = Field(
        default_factory=list
    )

    edges: list[DependencyEdge] = Field(
        default_factory=list
    )

    imports: list[ImportResolution] = Field(
        default_factory=list
    )

    circular_dependencies: list[CircularDependency] = Field(
        default_factory=list
    )

    statistics: DependencyGraphStatistics

    tree_truncated: bool = False

    graph_truncated: bool = False