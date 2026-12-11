"""What an IRI DMW issued names (K-4, ADR-0012): one form per kind of resource, as the
resolver in `identifiers.py` parses it and the IRI resolver route answers it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from dmw.content.public.process import BuiltinToolRef
    from dmw.data.knowledge.domain.result_keys import ResultReference
    from dmw.data.knowledge.domain.values import CurationDecisionId, DatasetId
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, ThreadId, TurnId
    from dmw.kernel.refs import (
        CollectionVersionRef,
        SegmentRef,
        ThreadEntryRef,
        VersionRef,
    )

type ExtractionPart = Literal[
    "graph",
    "provenance",
    "review",
    "carry_forward",
    "annotation",
    "target",
    "position",
    "quote",
    "statement",
    "statement_triple",
    "entity",
]


@dataclass(frozen=True, slots=True)
class ProjectIri:
    project_id: ProjectId


@dataclass(frozen=True, slots=True)
class ExtractionIri:
    source: ResultReference
    part: ExtractionPart
    annotation: int | None
    """Which annotation or statement, counting from 1, for the parts inside the assertion
    graph."""
    inner: str | None = None
    """For a statement's parts: the evidence or triple number, or the entity's local name."""


@dataclass(frozen=True, slots=True)
class DatasetIri:
    dataset_id: DatasetId
    version: int | None
    part: Literal["nanopublications"] | None = None
    """A version's nanopublication export, which answers as RDF of its own."""


@dataclass(frozen=True, slots=True)
class CurationDecisionIri:
    decision_id: CurationDecisionId
    provenance: bool = False
    """True for `curation-decisions/<id>/provenance`, the named graph of an acceptance."""


@dataclass(frozen=True, slots=True)
class ItemIri:
    """An item across its versions, which `dmwp:versionOf` names."""

    item_id: ItemId


@dataclass(frozen=True, slots=True)
class ItemVersionIri:
    reference: VersionRef
    segment: SegmentRef | None
    label: str | None
    workflow_step: str | None = None
    """A step's key in this Workflow version (`InstanceIris.workflow_step`)."""


@dataclass(frozen=True, slots=True)
class CollectionVersionIri:
    reference: CollectionVersionRef


@dataclass(frozen=True, slots=True)
class BuiltinToolIri:
    """A built-in tool shipped with DMW (`InstanceIris.builtin_tool`)."""

    reference: BuiltinToolRef


@dataclass(frozen=True, slots=True)
class ThreadIri:
    thread_id: ThreadId
    entry: ThreadEntryRef | None
    turn_id: TurnId | None
    step_run: tuple[str, int] | None = None
    """A step's run: its flattened key and the entry that requested it."""
    answer: ThreadEntryRef | None = None
    """A person's answer, by the entry that records it."""
    tool_call: ThreadEntryRef | None = None
    """An agent's DMW tool call, by the entry that records it."""
    step_input: str | None = None
    """With `step_run`: the name of a value the step run used (`step_run_input`)."""
    provenance: bool = False
    """The named graph of the run's provenance."""


@dataclass(frozen=True, slots=True)
class ChangeSetIri:
    """A change set, its merge (or an approval that informed it), or the named graph of the
    merge's provenance."""

    change_set_id: ChangeSetId
    part: Literal["change_set", "merge", "provenance"]


@dataclass(frozen=True, slots=True)
class CheckRunIri:
    """A check run, its report, or one result in the report."""

    check_run_id: str


@dataclass(frozen=True, slots=True)
class AgentIri:
    """A person (`users`), a connector, or a software agent."""

    kind: Literal["user", "connector", "software_agent"]
    identity: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LlmRouteIri:
    """An LLM route: its kind, its agent or API route, and the LLM it asks for."""

    identity: tuple[str, str, str]


@dataclass(frozen=True, slots=True)
class TermsIri:
    pass


type ResolvedIri = (
    ProjectIri
    | ExtractionIri
    | DatasetIri
    | CurationDecisionIri
    | ItemIri
    | ItemVersionIri
    | CollectionVersionIri
    | BuiltinToolIri
    | ThreadIri
    | ChangeSetIri
    | CheckRunIri
    | AgentIri
    | LlmRouteIri
    | TermsIri
)
