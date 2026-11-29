from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.intelligence import AnalyzerResult


class DependencyEcosystem(str, Enum):

    PYPI = "PyPI"

    NPM = "npm"

    MAVEN = "Maven"


class DependencyScope(str, Enum):

    RUNTIME = "runtime"

    DEVELOPMENT = "development"

    OPTIONAL = "optional"

    PEER = "peer"

    BUILD = "build"

    PROVIDED = "provided"

    UNKNOWN = "unknown"


class Dependency(BaseModel):

    name: str = Field(min_length=1)

    ecosystem: DependencyEcosystem

    version_constraint: str | None = None

    scope: DependencyScope

    manifest_path: str = Field(min_length=1)

    group: str | None = None

    extras: list[str] = Field(
        default_factory=list
    )

    marker: str | None = None

    is_direct_reference: bool = False


class ManifestAnalysis(BaseModel):

    path: str = Field(min_length=1)

    manifest_type: str

    dependency_count: int = Field(ge=0)


class DependencyAnalysisResult(AnalyzerResult):

    dependencies: list[Dependency] = Field(
        default_factory=list
    )

    manifests: list[ManifestAnalysis] = Field(
        default_factory=list
    )

    total_dependencies: int = Field(ge=0)

    unique_packages: int = Field(ge=0)

    total_manifests: int = Field(ge=0)

    analyzed_manifests: int = Field(ge=0)

    missing_manifests: int = Field(ge=0)

    failed_manifests: int = Field(ge=0)

    ecosystem_counts: dict[str, int] = Field(
        default_factory=dict
    )

    scope_counts: dict[str, int] = Field(
        default_factory=dict
    )

    tree_truncated: bool = False