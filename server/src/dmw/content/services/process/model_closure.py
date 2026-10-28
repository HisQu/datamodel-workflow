"""A content version's data model: its one pinned closure (AR-04; M-3, M-4, F73; built
provisionally, awaiting acceptance). Synchronous, for worker threads.

The one owner of which data model a content version has; every reader takes it from here,
never from the files shipped with the server:

- the process checks (`process_sources`);
- the type model (`process_contracts.closure_types`) and the data types agents read
  (`type_contracts`);
- DMW's vocabularies as agents search them (`dmw_vocabularies.py`);
- the Data model page and the ontology reads (`ontology.read_model_graph`).

What it holds:

- **Modules**: the content version's ontology modules, then those of each library version
  it pins, nearest first (`SearchedModules`, PG-5), each with its exact version and the
  library it comes from (NFR-16).
- **Graph**: each module's `graph` header, the domain model or an extension of the DMW
  process ontology (ADR-0029 V-c). A reader names the graphs it reads.
- **Core**: the DMW process ontology the closure uses, as `ModelCores` chooses it
  (`ontology_core.py`): today the shipped file for every closure.
- **Writer terms** (M-4): the core must declare every `dmwp:` term this server writes;
  `process_sources` refuses a core that does not.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.graph.ontology_core import missing_writer_terms
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import searched_modules
from dmw.kernel.checks import RdfGraphSource
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.process.graph.ontology_core import OntologyCore
    from dmw.content.services.context import ContentContext, ModelCores
    from dmw.content.services.process.project_libraries import (
        OntologyModuleVersion,
        SearchedModules,
    )
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import CollectionVersionRef

DOMAIN_GRAPHS: Final = frozenset({CheckedGraph.MODEL})
"""The domain model: what the Data model page, ontology reads and domain checks see."""
PROCESS_GRAPHS: Final = frozenset({CheckedGraph.PROCESS})
"""The extensions of the DMW process ontology: what process checks see beside the core."""


class ModuleReach(StrEnum):
    OWN = "own"
    """The content version's own modules; no library is opened."""
    PINNED = "pinned"
    """Its own, then each pinned library version's, nearest first."""


@final
class ModelClosure:
    """One content version's pinned closure. Short-lived, like the `SearchedModules` it
    reads through: each library is opened once, as a read reaches it."""

    __slots__ = ("_core", "_cores", "_searched")

    def __init__(self, searched: SearchedModules, cores: ModelCores) -> None:
        self._searched = searched
        self._cores = cores
        self._core: OntologyCore | None = None

    @property
    def version(self) -> CollectionVersionRef:
        return self._searched.own[0]

    @property
    def core(self) -> OntologyCore:
        if self._core is None:
            self._core = self._cores.core(self)
        return self._core

    def modules(
        self, graphs: frozenset[CheckedGraph] | None = None, reach: ModuleReach = ModuleReach.PINNED
    ) -> Iterator[OntologyModuleVersion]:
        """The modules of `graphs` (every graph for `None`) within `reach`, own first."""
        found = (
            self._searched.own_ontology_modules()
            if reach is ModuleReach.OWN
            else self._searched.ontology_modules()
        )
        return (module for module in found if graphs is None or module.graph in graphs)

    def process_sources(self) -> tuple[RdfGraphSource, ...]:
        """The process checks' model: the core, then the closure's process extensions, so
        process checks never see the domain model (PG-3). `STORED_CONTENT_INVALID` if the
        core lacks a term this server writes (M-4)."""
        missing = missing_writer_terms(self.core)
        if missing:
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "The project's DMW process ontology is older than this server: it lacks terms "
                "the server writes. Update the project's DMW basis.",
                details={"core": self.core.reference, "missing_terms": ", ".join(sorted(missing))},
            )
        return (
            RdfGraphSource(name=self.core.reference, turtle=self.core.vocabulary.turtle),
            *(
                RdfGraphSource(name=str(module.reference), turtle=module.content)
                for module in self.modules(PROCESS_GRAPHS)
            ),
        )


def model_closure(
    context: ContentContext, version: CollectionVersionRef, store: VersionStore | None = None
) -> ModelClosure:
    """The content version's pinned closure; `store` is its repository if the caller has it
    open."""
    return ModelClosure(searched_modules(context, version, store), context.model_cores)


@final
class ModelClosureService:
    """The closure for callers outside a worker thread, such as the MCP tools."""

    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def core(self, version: CollectionVersionRef) -> OntologyCore:
        """The DMW process ontology the content version's pinned closure uses."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        return await in_worker_thread(lambda: model_closure(self._context, version).core)
