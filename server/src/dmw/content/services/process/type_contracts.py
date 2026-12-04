"""One data type as a pinned closure has it (ADR-0032 D9; built provisionally, awaiting
acceptance): the contract an agent reads before it reuses or extends a type.

Everything comes from the content version the caller names, which a Thread binds: its
pinned closure (`model_closure.py`), that is its core, DMW's terms vocabulary and the
ontology modules of the content version and of the library versions it pins (PG-5). The
answer names each version it read. It reuses the owners of each fact: the type model
(`process_contracts.type_model`) for the lineage and base, the fit rules
(`declarations/fitting.py`) for which ports it fits, the listings for the steps and
Workflows, and the vocabulary index for labels and definitions. `read_dmw_term` answers
for DMW's vocabularies alone; this answers for the whole closure.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Literal, final

from dmw.content.process.datatypes.base_types import REPRESENTATIONS, Representation
from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
from dmw.content.process.declarations.fitting import fills, gives
from dmw.content.process.graph.dmw_vocabularies import (
    dmw_vocabulary_indexes,
    read_dmw_term,
)
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import model_closure
from dmw.content.term_alignment.vocabulary_index import vocabulary_index
from dmw.content.term_alignment.vocabulary_search import concept_read

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeLineage, TypeModel
    from dmw.content.process.declarations.model import InputDeclaration, OutputDeclaration
    from dmw.content.process.graph.ontology_core import OntologyCore
    from dmw.content.process.steps import StepDefinition
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_contracts import ProcessContractService
    from dmw.content.services.process.process_listing import (
        StepListingEntry,
        WorkflowListingEntry,
    )
    from dmw.content.term_alignment.vocabulary_index import VocabularyIndex
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

_MODULE_INDEX_NAME: Final = "ontology-module"


EXTENSION_RULES: Final = (
    "Reuse first: a type, step or Workflow of the closure that fits is used as it is.",
    "A new data type is an owl:Class whose rdfs:subClassOf reaches one usable type, in a "
    "reviewed ontology module of the project (item kind ontology_module), in the project's "
    "own namespace; core dmwp: terms are never restated.",
    "It keeps its parent's base: the runtime holds and checks its values as the base's, and "
    "the web app shows it with the nearest ancestor's view until one of its own is built.",
    "A new base type, value representation or view is a code change by the module that "
    "owns it, not an ontology change.",
    "An item may claim the type (P-18 `types`) once its module is merged; a port may name it "
    "in `accepts` or `produces`.",
)
"""How to propose an extension (types-tooling R7): drafts are proposals, reviewed in a
change set like any item."""


class TypeStatus(StrEnum):
    USABLE = "usable"
    """A data type with one base: a port may name it and a value may be held as it."""
    NO_SINGLE_BASE = "no_single_base"
    """A data type reaching no base, or two that don't extend one another: nothing fills
    it and it fills nothing."""
    NOT_A_DATA_TYPE = "not_a_data_type"
    """A class of the closure that does not reach `dmwp:Data`, such as a domain class."""
    UNKNOWN = "unknown"
    """No vocabulary of the closure declares it."""


@dataclass(frozen=True, slots=True)
class TypeUse:
    """A port of a step or Workflow the closure can use that the type fits: an input it
    fills, or an output that gives it. `alternatives` is the port's whole list of types,
    each with its cardinality and facets, never merged."""

    kind: Literal["step", "workflow"]
    reference: VersionRef
    name: str
    library: ProjectId | None
    port: str
    alternatives: tuple[TypeRef, ...]
    required: bool | None
    """For an input; `None` for an output."""
    has_default: bool | None
    tool: str | None = None
    """A tool step's tool version, or built-in tool."""


@dataclass(frozen=True, slots=True)
class TypeContract:
    version: CollectionVersionRef
    """The content version whose pinned closure was read."""
    core: tuple[str, ...]
    """DMW's vocabulary versions read: the closure's core and DMW's terms vocabulary."""
    modules: tuple[VersionRef, ...]
    """The ontology module versions read: the content version's, then its libraries'."""
    iri: str
    status: TypeStatus
    term: JsonValue
    """Labels, definitions and neighbourhood where a vocabulary of the closure declares
    it; `None` otherwise. A core term says `abstract` or `reserved_for` where it is no
    type to use."""
    defined_in: str | None
    """The core vocabulary version or ontology module version that declares it."""
    lineage: TypeLineage
    labels: Mapping[str, str | None]
    """The label of each class of the lineage."""
    filled_inputs: tuple[TypeUse, ...]
    """The inputs a value of the type fills."""
    giving_outputs: tuple[TypeUse, ...]
    """The outputs that may give it, directly or as a change set that may hold it."""
    total_filled_inputs: int
    total_giving_outputs: int
    representation: Representation | None
    """How the runtime holds a value of its base; `None` without a single base."""
    extension: tuple[str, ...] = EXTENSION_RULES


@final
class TypeContractService:
    __slots__ = ("_context", "_contracts")

    def __init__(self, context: ContentContext, contracts: ProcessContractService) -> None:
        self._context = context
        self._contracts = contracts

    async def contract(
        self, version: CollectionVersionRef, iri: str, *, limit: int
    ) -> TypeContract:
        """The type `iri` as the content version's pinned closure has it, with at most
        `limit` inputs and `limit` outputs it fits."""
        types = await self._contracts.type_model(version)
        steps = (await self._contracts.list_steps(version, text_filter=None)).steps
        workflows = (await self._contracts.list_workflows(version, text_filter=None)).workflows
        sources = await in_worker_thread(lambda: self._sources(version))
        filled_inputs, giving_outputs = _uses(iri, steps, workflows, types)
        lineage = types.lineage(iri)
        found = sources.declaring(iri)
        return TypeContract(
            version=version,
            core=tuple(index.reference for index in sources.core_indexes),
            modules=sources.modules,
            iri=iri,
            status=_status(iri, types, declared=found is not None),
            term=_term(sources.core, iri, found),
            defined_in=None if found is None else found.reference,
            lineage=lineage,
            labels={item.iri: sources.label(item.iri) for item in lineage.classes},
            filled_inputs=tuple(filled_inputs[:limit]),
            giving_outputs=tuple(giving_outputs[:limit]),
            total_filled_inputs=len(filled_inputs),
            total_giving_outputs=len(giving_outputs),
            representation=None if lineage.base is None else REPRESENTATIONS[lineage.base],
        )

    async def workflows_giving(
        self, version: CollectionVersionRef, iri: str
    ) -> tuple[VersionRef, ...]:
        """The Workflows the version offers whose outputs may give the type `iri` or a kind of
        it, by the contract's rule for giving outputs: what a Workflow makes, whatever it
        starts from. A start asks it to know whether the Workflow's person steps release (F17)."""
        types = await self._contracts.type_model(version)
        workflows = (await self._contracts.list_workflows(version, text_filter=None)).workflows
        wanted = TypeRef(type=iri, many=True)
        return tuple(
            entry.reference
            for entry in workflows
            if gives(entry.declarations.outputs, wanted, types)
        )

    def _sources(self, version: CollectionVersionRef) -> _Sources:
        codec = self._context.item_files
        closure = model_closure(self._context, version)
        modules = tuple(closure.modules())
        return _Sources(
            core=closure.core,
            core_indexes=dmw_vocabulary_indexes(closure.core),
            module_indexes=tuple(
                vocabulary_index(
                    _MODULE_INDEX_NAME,
                    str(module.reference),
                    codec.rdf.parse(module.content).graph.triples,
                    (),
                    prefixes={},  # read by IRI only, never searched
                )
                for module in modules
            ),
            modules=tuple(module.reference for module in modules),
        )


@dataclass(frozen=True, slots=True)
class _Sources:
    core: OntologyCore
    core_indexes: tuple[VocabularyIndex, ...]
    module_indexes: tuple[VocabularyIndex, ...]
    modules: tuple[VersionRef, ...]

    def declaring(self, iri: str) -> VocabularyIndex | None:
        """DMW's vocabulary that declares the IRI, else the first module that does."""
        return next(
            (index for index in (*self.core_indexes, *self.module_indexes) if iri in index.terms),
            None,
        )

    def label(self, iri: str) -> str | None:
        found = self.declaring(iri)
        return None if found is None else found.terms[iri].display_label


def _status(iri: str, types: TypeModel, *, declared: bool) -> TypeStatus:
    if types.is_data_type(iri):
        return TypeStatus.USABLE if types.base_of(iri) is not None else TypeStatus.NO_SINGLE_BASE
    return TypeStatus.NOT_A_DATA_TYPE if declared or iri in types.parents else TypeStatus.UNKNOWN


def _term(core: OntologyCore, iri: str, found: VocabularyIndex | None) -> JsonValue:
    if found is None:
        return None
    if found.name != _MODULE_INDEX_NAME:
        # DMW's own read, with its `abstract` and `reserved_for` marks.
        return read_dmw_term(core, iri)
    return concept_read(found, found.terms[iri])


def _uses(
    iri: str,
    steps: Iterable[StepListingEntry],
    workflows: Iterable[WorkflowListingEntry],
    types: TypeModel,
) -> tuple[list[TypeUse], list[TypeUse]]:
    """The ports of the listed steps and Workflows the type fits, by D7's rules."""
    given = GivenType(types=(iri,))
    # Many: an output that gives a list of the type gives it too.
    wanted = TypeRef(type=iri, many=True)
    listed: list[_Listed] = [
        _Listed(
            "step",
            entry.reference,
            entry.name,
            entry.library,
            entry.declarations.inputs,
            entry.declarations.outputs,
            _tool_of(entry.definition),
        )
        for entry in steps
    ]
    listed.extend(
        _Listed(
            "workflow",
            entry.reference,
            entry.name,
            entry.library,
            entry.declarations.inputs,
            entry.declarations.outputs,
            None,
        )
        for entry in workflows
    )
    filled_inputs = [
        item.use(declaration.name, declaration.accepts, declaration)
        for item in listed
        for declaration in item.inputs
        if any(fills(given, reference, types) for reference in declaration.accepts)
    ]
    giving_outputs = [
        item.use(output.name, output.produces, None)
        for item in listed
        for output in item.outputs
        if gives((output,), wanted, types)
    ]
    return filled_inputs, giving_outputs


@dataclass(frozen=True, slots=True)
class _Listed:
    kind: Literal["step", "workflow"]
    reference: VersionRef
    name: str
    library: ProjectId | None
    inputs: tuple[InputDeclaration, ...]
    outputs: tuple[OutputDeclaration, ...]
    tool: str | None

    def use(
        self, port: str, alternatives: tuple[TypeRef, ...], declaration: InputDeclaration | None
    ) -> TypeUse:
        return TypeUse(
            kind=self.kind,
            reference=self.reference,
            name=self.name,
            library=self.library,
            port=port,
            alternatives=alternatives,
            required=None if declaration is None else declaration.required,
            has_default=None if declaration is None else declaration.default is not None,
            tool=self.tool,
        )


def _tool_of(definition: StepDefinition) -> str | None:
    return definition.tool if isinstance(definition, ToolStepDefinition) else None
