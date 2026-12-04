"""The IRIs DMW issues (K-4, ADR-0012): pure functions of IDs and version references under
one configured base, and their parser, so the server resolves every IRI it issued.

IDs are global UUIDv7s and references carry their versions, so no IRI repeats the project.
A segment that is not a DMW ID (a route or model name, a segment path) is percent-encoded.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal
from urllib.parse import quote, unquote

from dmw.data.knowledge.domain.values import CurationDecisionId, DatasetId
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.instance_iris import DEFAULT_LLM, LOCAL_ENTITY_NAME, InstanceIris
from dmw.kernel.refs import (
    CollectionVersionRef,
    ResultKey,
    SegmentPath,
    SegmentRef,
    ThreadEntryRef,
    VersionRef,
)

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.result_keys import ResultReference
    from dmw.kernel.dmw_terms import ProvenanceRole
    from dmw.kernel.rdf import Iri

TERMS_PATH: Final = "terms"
"""Where DMW's provenance terms were minted before they moved to `dmwt:` (ID-6, W-13); the
resolver still reads it."""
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


@dataclass(frozen=True, slots=True)
class CurationDecisionIri:
    decision_id: CurationDecisionId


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
class ThreadIri:
    thread_id: ThreadId
    entry: ThreadEntryRef | None
    turn_id: TurnId | None
    step_run: tuple[str, int] | None = None
    """A step's run: its flattened key and the entry that requested it."""
    answer: ThreadEntryRef | None = None
    """A person's answer, by the entry that records it."""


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
    | ItemVersionIri
    | CollectionVersionIri
    | ThreadIri
    | AgentIri
    | LlmRouteIri
    | TermsIri
)


class KnowledgeIris(InstanceIris):
    """Every IRI form of K-4 under `base` (scheme, host and path, no final slash); the
    forms other modules write too come from the kernel's `InstanceIris`."""

    __slots__ = ()

    def at(self, path: str) -> Iri:
        """The IRI with this path below the base, as the resolver at `/id` receives it."""
        return self._base.child(path)

    def extraction(self, source: ResultReference) -> Iri:
        """The extraction result, which is also its assertion graph."""
        graph = self._base.child("extractions", str(source.thread_id), str(source.entry_number))
        if isinstance(source, ResultKey) and source.revision:
            return graph.child("revisions", str(source.revision))
        return graph

    def provenance_graph(self, source: ResultReference) -> Iri:
        return self.extraction(source).child("provenance")

    def annotation(self, source: ResultReference, number: int) -> Iri:
        return self.extraction(source).child("annotations", str(number))

    def target(self, source: ResultReference, number: int) -> Iri:
        return self.annotation(source, number).child("target")

    def position_selector(self, source: ResultReference, number: int) -> Iri:
        return self.target(source, number).child("position")

    def quote_selector(self, source: ResultReference, number: int) -> Iri:
        return self.target(source, number).child("quote")

    def statement(self, source: ResultReference, number: int) -> Iri:
        """A statement of instance data (K-9)."""
        return self.extraction(source).child("statements", str(number))

    def statement_target(self, source: ResultReference, number: int, evidence: int) -> Iri:
        return self.statement(source, number).child("targets", str(evidence))

    def statement_triple(self, source: ResultReference, number: int, index: int) -> Iri:
        return self.statement(source, number).child("triples", str(index))

    def dataset(self, dataset_id: DatasetId) -> Iri:
        return self._base.child("datasets", str(dataset_id))

    def dataset_version(self, dataset_id: DatasetId, number: int) -> Iri:
        """The version, which is also the name of its metadata graph."""
        return self.dataset(dataset_id).child("versions", str(number))

    def curation_decision(self, decision_id: CurationDecisionId) -> Iri:
        return self._base.child("curation-decisions", str(decision_id))

    def blank_node(self, reference: VersionRef, label: str) -> Iri:
        """The IRI that stands for a blank node of an item version's graph (RDF 1.1
        skolemisation), named by its canonical label."""
        return self.item_version(reference).child("blank-nodes", label)

    def label(self, label_list: VersionRef, key: str) -> Iri:
        return self.item_version(label_list).child("labels", key)

    def connector(self, connector_id: ConnectorId) -> Iri:
        return self._base.child("connectors", str(connector_id))

    def association(self, activity: Iri, role: ProvenanceRole, agent: Iri) -> Iri:
        """`activity`'s qualified association with `agent` in `role` (PROV-O), named by the
        last path segment of the agent's IRI."""
        return activity.child("associations", role.value, agent.value.rsplit("/", 1)[-1])

    def software_agent(self, route_kind: str, route_name: str, model: str | None) -> Iri:
        return self._base.child(
            "software-agents",
            _segment(route_kind),
            _segment(route_name),
            _segment(model or DEFAULT_LLM),
        )

    def resolve(self, path: str) -> ResolvedIri:
        """What the IRI with this path below the base names; `invalid_identifier` for a
        path DMW never issues."""
        segments = tuple(unquote(segment) for segment in path.strip("/").split("/"))
        try:
            resolved = _resolve_segments(segments)
        except DmwError as error:
            raise _not_issued(path) from error
        if resolved is None:
            raise _not_issued(path)
        return resolved


def _resolve_segments(  # noqa: PLR0911, PLR0912 - one case per IRI form
    segments: tuple[str, ...],
) -> ResolvedIri | None:
    match segments:
        case ("projects", project):
            return ProjectIri(ProjectId.parse(project))
        case ("extractions", thread, entry, *rest):
            if len(rest) >= 2 and rest[0] == "revisions":
                source = ResultKey.parse(f"{thread}#{entry}/r{rest[1]}")
                return _extraction(source, tuple(rest[2:]))
            return _extraction(ThreadEntryRef.parse(f"{thread}#{entry}"), tuple(rest))
        case ("datasets", dataset):
            return DatasetIri(DatasetId.parse(dataset), None)
        case ("datasets", dataset, "versions", number) if number.isdecimal() and int(number) >= 1:
            return DatasetIri(DatasetId.parse(dataset), int(number))
        case ("curation-decisions", decision) | (
            "curation-decisions",
            decision,
            "associations",
            _,
            _,
        ):
            return CurationDecisionIri(CurationDecisionId.parse(decision))
        case ("items", item, "versions", blob, *rest):
            return _item_version(VersionRef.parse(f"{item}@{blob}"), tuple(rest))
        case ("collections", collection, "versions", commit):
            return CollectionVersionIri(CollectionVersionRef.parse(f"{collection}@{commit}"))
        case ("threads", thread):
            return ThreadIri(ThreadId.parse(thread), None, None)
        case ("threads", thread, "entries", entry):
            reference = ThreadEntryRef.parse(f"{thread}#{entry}")
            return ThreadIri(reference.thread_id, reference, None)
        case ("threads", thread, "turns", turn) | (
            "threads",
            thread,
            "turns",
            turn,
            "associations",
            _,
            _,
        ):
            return ThreadIri(ThreadId.parse(thread), None, TurnId.parse(turn))
        case ("threads", thread, "steps", key, "runs", entry) if entry.isdecimal():
            return ThreadIri(ThreadId.parse(thread), None, None, step_run=(key, int(entry)))
        case ("threads", thread, "answers", entry) | (
            "threads",
            thread,
            "answers",
            entry,
            "associations",
            _,
            _,
        ):
            answer = ThreadEntryRef.parse(f"{thread}#{entry}")
            return ThreadIri(answer.thread_id, None, None, answer=answer)
        case ("users", user):
            return AgentIri("user", (str(UserId.parse(user)),))
        case ("connectors", connector):
            return AgentIri("connector", (str(ConnectorId.parse(connector)),))
        case ("software-agents", route_kind, route_name, model):
            return AgentIri("software_agent", (route_kind, route_name, model))
        case ("routes", route_kind, route_name, llm):
            return LlmRouteIri((route_kind, route_name, llm))
        case (term,) if term == TERMS_PATH:
            return TermsIri()
        case _:
            return None


def _extraction(  # noqa: PLR0911 - one return per IRI form
    source: ResultReference, rest: tuple[str, ...]
) -> ExtractionIri | None:
    match rest:
        case ():
            return ExtractionIri(source, "graph", None)
        case ("provenance",):
            return ExtractionIri(source, "provenance", None)
        case ("review",) | ("review", "associations", _, _):
            # A person's review before W-13; now an answer (`InstanceIris.answer`).
            return ExtractionIri(source, "review", None)
        case ("carry-forward",) | ("carry-forward", "associations", _, _):
            return ExtractionIri(source, "carry_forward", None)
        case ("annotations", number, *inner) if number.isdecimal() and int(number) >= 1:
            part = _ANNOTATION_PARTS.get(tuple(inner))
            return ExtractionIri(source, part, int(number)) if part is not None else None
        case ("statements", number, *inner) if number.isdecimal() and int(number) >= 1:
            return _statement_part(source, int(number), tuple(inner))
        case ("entities", local) if LOCAL_ENTITY_NAME.match(local):
            return ExtractionIri(source, "entity", None, local)
        case _:
            return None


def _statement_part(
    source: ResultReference, number: int, rest: tuple[str, ...]
) -> ExtractionIri | None:
    match rest:
        case ():
            return ExtractionIri(source, "statement", number)
        case ("triples", index) if index.isdecimal() and int(index) >= 1:
            return ExtractionIri(source, "statement_triple", number, index)
        case ("targets", index, *inner) if index.isdecimal() and int(index) >= 1:
            part = _ANNOTATION_PARTS.get(("target", *inner))
            return ExtractionIri(source, part, number, index) if part is not None else None
        case _:
            return None


_ANNOTATION_PARTS: Final[dict[tuple[str, ...], ExtractionPart]] = {
    (): "annotation",
    ("target",): "target",
    ("target", "position"): "position",
    ("target", "quote"): "quote",
}


def _item_version(reference: VersionRef, rest: tuple[str, ...]) -> ItemVersionIri | None:
    match rest:
        case ():
            return ItemVersionIri(reference, None, None)
        case ("labels", key):
            return ItemVersionIri(reference, None, key)
        case ("steps", key):
            return ItemVersionIri(reference, None, None, workflow_step=key)
        case ("blank-nodes", _):
            return ItemVersionIri(reference, None, None)
        case ("segments", *steps) if steps:
            path = SegmentPath.parse("/".join(steps))
            return ItemVersionIri(
                reference, SegmentRef(document=reference, segment_path=path), None
            )
        case _:
            return None


def _segment(text: str) -> str:
    return quote(text, safe="")


def _not_issued(path: str) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_IDENTIFIER,
        "DMW issues no IRI of this form.",
        details={"identifier_kind": "iri", "path": path[:200]},
    )
