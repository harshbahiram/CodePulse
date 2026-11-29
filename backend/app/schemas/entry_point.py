from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.intelligence import AnalyzerResult


class EntryPointType(str, Enum):

    FASTAPI = "fastapi"

    FLASK = "flask"

    DJANGO_WSGI = "django_wsgi"

    DJANGO_ASGI = "django_asgi"

    DJANGO_MANAGEMENT = "django_management"

    PYTHON_MAIN = "python_main"

    PYTHON_CLI = "python_cli"

    STREAMLIT = "streamlit"

    REACT = "react"

    NODE_MAIN = "node_main"

    NPM_SCRIPT = "npm_script"

    DOCKER_CMD = "docker_cmd"

    DOCKER_ENTRYPOINT = "docker_entrypoint"

    CONVENTIONAL = "conventional"


class EntryPointConfidence(str, Enum):

    HIGH = "high"

    MEDIUM = "medium"

    LOW = "low"


class EntryPoint(BaseModel):

    path: str = Field(min_length=1)

    entry_type: EntryPointType

    confidence: EntryPointConfidence

    symbol: str | None = None

    line_number: int | None = Field(
        default=None,
        ge=1
    )

    evidence: str

    content_verified: bool = False


class EntryPointAnalysisResult(AnalyzerResult):

    entry_points: list[EntryPoint] = Field(
        default_factory=list
    )

    total_entry_points: int = Field(ge=0)

    total_candidate_files: int = Field(ge=0)

    analyzed_files: int = Field(ge=0)

    missing_files: int = Field(ge=0)

    failed_files: int = Field(ge=0)

    type_counts: dict[str, int] = Field(
        default_factory=dict
    )

    confidence_counts: dict[str, int] = Field(
        default_factory=dict
    )

    tree_truncated: bool = False

    results_truncated: bool = False