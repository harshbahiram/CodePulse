from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.intelligence import AnalyzerResult


class ProjectType(str, Enum):

    BACKEND = "backend"

    FRONTEND = "frontend"

    FULL_STACK = "full_stack"

    MACHINE_LEARNING = "machine_learning"

    LIBRARY = "library"

    INFRASTRUCTURE = "infrastructure"

    APPLICATION = "application"

    UNKNOWN = "unknown"


class RepositoryOrganization(str, Enum):

    SINGLE_PROJECT = "single_project"

    MULTI_PROJECT = "multi_project"

    MONOREPO = "monorepo"

    UNKNOWN = "unknown"


class DirectoryClassification(BaseModel):

    path: str

    role: str

    depth: int = Field(ge=1)

    file_count: int = Field(ge=0)


class ProjectRoot(BaseModel):

    path: str

    manifests: list[str] = Field(
        default_factory=list
    )

    ecosystems: list[str] = Field(
        default_factory=list
    )

    frameworks: list[str] = Field(
        default_factory=list
    )

    project_type: ProjectType


class StructureEvidence(BaseModel):

    category: str

    path: str

    detail: str


class StructureStatistics(BaseModel):

    total_files: int = Field(ge=0)

    total_directories: int = Field(ge=0)

    source_files: int = Field(ge=0)

    test_files: int = Field(ge=0)

    documentation_files: int = Field(ge=0)

    configuration_files: int = Field(ge=0)

    other_files: int = Field(ge=0)

    ignored_files: int = Field(ge=0)

    max_depth: int = Field(ge=0)


class StructureAnalysisResult(AnalyzerResult):

    project_type: ProjectType

    organization: RepositoryOrganization

    project_roots: list[ProjectRoot] = Field(
        default_factory=list
    )

    directories: list[DirectoryClassification] = Field(
        default_factory=list
    )

    evidence: list[StructureEvidence] = Field(
        default_factory=list
    )

    statistics: StructureStatistics

    has_tests: bool

    has_documentation: bool

    has_infrastructure: bool

    tree_truncated: bool = False