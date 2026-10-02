"""The fields consumed by the retained record viewer, independent of storage models."""

from collections.abc import Sequence
from typing import Any, Protocol


class RawRecord(Protocol):
    header: str
    subentries: list[str]


class AnnotationRecord(Protocol):
    version: str

    @property
    def header_entities(self) -> Sequence[Any]: ...

    @property
    def subentry_entities(self) -> Sequence[Any]: ...

    @property
    def ontology(self) -> Any: ...


class OntologyRecord(Protocol):
    version: str
    mongo_id: str
    explanation: str

    @property
    def tbox(self) -> Any: ...

    @property
    def abox(self) -> Any: ...
