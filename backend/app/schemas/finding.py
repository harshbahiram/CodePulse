import hashlib
import json

from enum import Enum

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator
)


class FindingSeverity(str, Enum):

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class FindingConfidence(str, Enum):

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class FindingCategory(str, Enum):

    CODE_QUALITY = "code_quality"
    SECURITY = "security"
    ARCHITECTURE = "architecture"
    PERFORMANCE = "performance"
    DEPENDENCY = "dependency"
    INFRASTRUCTURE = "infrastructure"


class FindingType(str, Enum):

    COMPLEXITY = "complexity"
    MAINTAINABILITY = "maintainability"
    DUPLICATION = "duplication"
    DEAD_CODE = "dead_code"
    UNUSED_IMPORT = "unused_import"
    CODE_SMELL = "code_smell"
    ERROR_HANDLING = "error_handling"
    POTENTIAL_BUG = "potential_bug"
    DOCUMENTATION = "documentation"
    STYLE = "style"
    OTHER = "other"
    HARDCODED_SECRET = "hardcoded_secret"
    SQL_INJECTION = "sql_injection"
    COMMAND_INJECTION = "command_injection"
    DANGEROUS_FUNCTION = "dangerous_function"
    INSECURE_CRYPTOGRAPHY = "insecure_cryptography"
    INSECURE_CONFIGURATION = "insecure_configuration"
    UNSAFE_DESERIALIZATION = "unsafe_deserialization"
    VULNERABLE_DEPENDENCY = "vulnerable_dependency"
    PATH_TRAVERSAL = "path_traversal"
    INSECURE_RANDOMNESS = "insecure_randomness"
    INSECURE_TRANSPORT = "insecure_transport"
    LAYER_VIOLATION = "layer_violation"
    HIGH_COUPLING = "high_coupling"
    LOW_COHESION = "low_cohesion"
    CIRCULAR_DEPENDENCY = "circular_dependency"
    GOD_MODULE = "god_module"
    ARCHITECTURAL_COMPLEXITY = "architectural_complexity"
    INEFFICIENT_LOOP = "inefficient_loop"
    REPEATED_COMPUTATION = "repeated_computation"
    INEFFICIENT_DATA_STRUCTURE = "inefficient_data_structure"
    N_PLUS_ONE_QUERY = "n_plus_one_query"
    INEFFICIENT_DATABASE_QUERY = "inefficient_database_query"
    RESOURCE_LEAK = "resource_leak"
    BLOCKING_ASYNC_OPERATION = "blocking_async_operation"
    EXCESSIVE_MEMORY_USAGE = "excessive_memory_usage"
    INEFFICIENT_STRING_OPERATION = "inefficient_string_operation"
    INEFFICIENT_ALGORITHM = "inefficient_algorithm"
    EXCESSIVE_MEMORY = "excessive_memory"
    REDUNDANT_COMPUTATION = "redundant_computation"
    BLOCKING_OPERATION = "blocking_operation"
    DATABASE_WRITE_IN_LOOP = "database_write_in_loop"
    REPEATED_TRANSACTION_COMMIT = "repeated_transaction_commit"
    UNBOUNDED_DATABASE_QUERY = "unbounded_database_query"
    INEFFICIENT_BULK_OPERATION = "inefficient_bulk_operation"
    REDUNDANT_COLLECTION_COPY = "redundant_collection_copy"
    UNBOUNDED_FILE_READ = "unbounded_file_read"

class FindingLocation(BaseModel):

    file_path: str = Field(
        min_length=1,
        max_length=4096
    )

    start_line: int = Field(ge=1)

    end_line: int | None = Field(
        default=None,
        ge=1
    )

    start_column: int | None = Field(
        default=None,
        ge=0
    )

    end_column: int | None = Field(
        default=None,
        ge=0
    )

    symbol: str | None = Field(
        default=None,
        max_length=500
    )

    @field_validator("file_path")
    @classmethod
    def validate_file_path(cls, value):

        if (
            "\\" in value
            or "\x00" in value
            or ":" in value
            or any(
                part in {"", ".", ".."}
                for part in value.split("/")
            )
        ):

            raise ValueError(
                "Invalid repository-relative file path"
            )

        return value

    @model_validator(mode="after")
    def validate_location(self):

        if (
            self.end_line is not None
            and self.end_line < self.start_line
        ):

            raise ValueError(
                "End line cannot precede start line"
            )

        if (
            self.end_line in {None, self.start_line}
            and self.start_column is not None
            and self.end_column is not None
            and self.end_column < self.start_column
        ):

            raise ValueError(
                "End column cannot precede start column"
            )

        return self 

class FindingEvidence(BaseModel):

    description: str = Field(
        min_length=1,
        max_length=1000
    )

    metric_name: str | None = Field(
        default=None,
        max_length=100
    )

    observed_value: int | float | None = None

    threshold_value: int | float | None = None


class SeverityStatistics(BaseModel):

    critical: int = Field(default=0, ge=0)

    high: int = Field(default=0, ge=0)

    medium: int = Field(default=0, ge=0)

    low: int = Field(default=0, ge=0)

    info: int = Field(default=0, ge=0)

    @property
    def total(self) -> int:

        return (
            self.critical
            + self.high
            + self.medium
            + self.low
            + self.info
        )


class Finding(BaseModel):

    rule_id: str = Field(
        pattern=r"^[A-Z][A-Z0-9]*-[0-9]{3,}$",
        max_length=50
    )

    rule_version: str = Field(
        default="1.0.0",
        max_length=30
    )

    title: str = Field(
        min_length=1,
        max_length=200
    )

    description: str = Field(
        min_length=1,
        max_length=2000
    )

    category: FindingCategory

    finding_type: FindingType

    severity: FindingSeverity

    confidence: FindingConfidence

    location: FindingLocation

    related_locations: list[FindingLocation] = Field(
        default_factory=list,
        max_length=100
    )

    evidence: list[FindingEvidence] = Field(
        default_factory=list,
        max_length=20
    )

    recommendation: str = Field(
        min_length=1,
        max_length=2000
    )

    fingerprint: str = Field(
        default="",
        max_length=64
    )

    @model_validator(mode="after")
    def generate_fingerprint(self):

        identity = {
            "rule_id": self.rule_id,
            "file_path": self.location.file_path,
            "symbol": self.location.symbol,
            "start_line": self.location.start_line,
            "start_column": self.location.start_column
        }

        payload = json.dumps(
            identity,
            sort_keys=True,
            separators=(",", ":")
        )

        self.fingerprint = hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

        return self