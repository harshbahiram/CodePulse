from abc import ABC, abstractmethod

from typing import Generic, TypeVar

from app.schemas.intelligence import (
    RepositoryContext,
    AnalyzerResult
)


ResultType = TypeVar(
    "ResultType",
    bound=AnalyzerResult
)


class BaseAnalyzer(ABC, Generic[ResultType]):

    @property
    @abstractmethod
    def name(self) -> str:

        """Return the unique analyzer name."""

        raise NotImplementedError

    @abstractmethod
    def analyze(
        self,
        context: RepositoryContext
    ) -> ResultType:

        """Analyze repository context and return a result."""

        raise NotImplementedError