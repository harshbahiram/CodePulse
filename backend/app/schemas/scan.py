from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.intelligence_policy import MAX_INTELLIGENCE_FILES, MAX_INTELLIGENCE_BYTES
from app.schemas.repository import RepositoryRequest

Category = Literal["intelligence", "code_quality", "security", "architecture", "performance"]
CATEGORIES = ("intelligence", "code_quality", "security", "architecture", "performance")


class ScanOptions(BaseModel):
    categories: list[Category] = Field(default_factory=lambda: list(CATEGORIES), min_length=1, max_length=5)
    include_ai: bool = False
    layer_policy_enabled: bool = False
    max_files: int = Field(default=MAX_INTELLIGENCE_FILES, ge=1, le=MAX_INTELLIGENCE_FILES)
    max_bytes: int = Field(default=MAX_INTELLIGENCE_BYTES, ge=1, le=MAX_INTELLIGENCE_BYTES)

    @field_validator("categories")
    @classmethod
    def canonical_order(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("Duplicate analysis category")
        return [name for name in CATEGORIES if name in value]


class ScanRequest(RepositoryRequest):
    options: ScanOptions = Field(default_factory=ScanOptions)
