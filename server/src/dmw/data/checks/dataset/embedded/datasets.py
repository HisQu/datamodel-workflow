"""The embedded adapter's `RdfDatasets`: run datasets on rdflib, pyoxigraph, `reasonable` and
the SHACL engine `data.checks.shacl_engine` picks, in the server's own process."""

from __future__ import annotations

from importlib.metadata import version
from typing import TYPE_CHECKING, final

from dmw.data.checks.dataset.embedded.held_graphs import HeldVocabularyCache
from dmw.data.checks.dataset.embedded.run_dataset import EmbeddedDataset
from dmw.data.checks.dataset.embedded.shacl.validators import library_versions, shacl_validator

if TYPE_CHECKING:
    from dmw.data.checks.dataset.ports import DatasetSpec
    from dmw.data.checks.outcomes import CheckLimits, RunBudget
    from dmw.kernel.config import ShaclEngineName


@final
class EmbeddedDatasets:
    """Thread-safe: an engine may run several checks at once."""

    __slots__ = ("_held_vocabularies", "_validator")

    def __init__(self, shacl_engine: ShaclEngineName) -> None:
        self._validator = shacl_validator(shacl_engine)
        self._held_vocabularies = HeldVocabularyCache()

    @property
    def description(self) -> str:
        versions = (
            *library_versions(self._validator),
            *(f"{name} {version(name)}" for name in ("reasonable", "pyoxigraph", "rdflib")),
        )
        return f"SHACL engine {self._validator.engine}; {', '.join(versions)}"

    def open(self, spec: DatasetSpec, limits: CheckLimits, budget: RunBudget) -> EmbeddedDataset:
        held = self._held_vocabularies.of(spec.held, spec.derivation_rules, limits, budget)
        return EmbeddedDataset(spec, limits, budget, held=held, validator=self._validator)
