from abc import ABC, abstractmethod

from dataclasses import dataclass
from typing import Mapping

from app.rules.base import RuleMetadata

from app.parsers.python_parser import (
    ParsedPythonFile
)

from app.schemas.finding import Finding


@dataclass(frozen=True, slots=True)
class RepositoryRuleContext:

    parsed_files: Mapping[
        str,
        ParsedPythonFile
    ]


@dataclass(frozen=True, slots=True)
class RepositoryRuleOutput:

    findings: list[Finding]

    truncated: bool = False


class BaseRepositoryRule(ABC):

    @property
    @abstractmethod
    def metadata(self) -> RuleMetadata:

        raise NotImplementedError

    @abstractmethod
    def analyze(
        self,
        context: RepositoryRuleContext
    ) -> RepositoryRuleOutput:

        raise NotImplementedError