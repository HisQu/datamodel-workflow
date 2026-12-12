"""The recorded facts one extraction result is built from (K-2, threads.md T-14).

Module C folds its log into these values and hands them to module D; D never reads the
log. Every field is a fact the server recorded: entries, versions, route, agent, model,
people and times. Nothing here comes from what a model wrote about its own work. The
annotation notes are extracted data and go into the assertion graph only.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Final, Literal

from pydantic import Field, StringConstraints, model_validator

from dmw.content.public.process import FlatStepKey
from dmw.data.knowledge.domain.values import KeyName, KnowledgeModel, ShortText
from dmw.kernel.checks import ClaimKind, is_explicit_claim
from dmw.kernel.ids import ChangeSetId, ThreadId
from dmw.kernel.json_forms import JcsDigest
from dmw.kernel.reference_texts import (
    CollectionVersionRefText,
    ConnectorIdText,
    ProjectIdText,
    ResultKeyText,
    SegmentRefText,
    ThreadEntryRefText,
    ThreadIdText,
    TurnIdText,
    UserIdText,
    VersionRefText,
    parsed_by,
)
from dmw.kernel.refs import ResultKey, SegmentRef, ThreadEntryRef, VersionRef

MAXIMUM_QUOTE: Final = 2000
MAXIMUM_NOTE: Final = 2000
AbsoluteIri = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9+.-]*:[^\s<>\"{}|\\^`]+$")
]
EntryNumber = Annotated[int, Field(ge=1)]


class RecordedAnnotation(KnowledgeModel):
    """One annotation as the log holds it: half-open code-point offsets into the text of
    the document version the segment belongs to."""

    segment: SegmentRefText
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(ge=1)]
    quote: Annotated[str, StringConstraints(min_length=1, max_length=MAXIMUM_QUOTE)]
    label: KeyName
    note: Annotated[str, StringConstraints(max_length=MAXIMUM_NOTE)]

    @model_validator(mode="after")
    def _span_is_ordered(self) -> RecordedAnnotation:
        if self.end <= self.start:
            message = "an annotation ends after it starts"
            raise ValueError(message)
        return self


class RecordedEvidence(KnowledgeModel):
    """The span that says a statement of instance data (K-9)."""

    segment: SegmentRefText
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(ge=1)]
    quote: Annotated[str, StringConstraints(min_length=1, max_length=MAXIMUM_QUOTE)]


class RecordedStatement(KnowledgeModel):
    """One statement of instance data: canonical N-Triples lines whose individuals are
    `urn:dmw:entity:<local name>`, the spans that say them, and a note."""

    triples: Annotated[tuple[str, ...], Field(min_length=1)]
    evidence: Annotated[tuple[RecordedEvidence, ...], Field(min_length=1)]
    note: Annotated[str, StringConstraints(max_length=MAXIMUM_NOTE)]
    claim: ClaimKind = Field(default=ClaimKind.EXPLICIT, exclude_if=is_explicit_claim)
    """What it claims about the passage (R6). Left out when explicit, so a record stored
    before R6 reads, and dumps, as it did."""

    def evidence_on(self, document: VersionRef | None) -> tuple[tuple[int, RecordedEvidence], ...]:
        """The spans visible on a document, keeping their original numbers in the statement."""
        return tuple(
            (index, span)
            for index, span in enumerate(self.evidence, start=1)
            if document is None or SegmentRef.parse(span.segment).document == document
        )


class InstanceDataFacts(KnowledgeModel):
    """Instance data of one document version against one version of the project's model."""

    model: CollectionVersionRefText
    entity_root: ThreadEntryRefText | None = None
    """The result whose lineage names the individuals (Q-118 (b)): the first result this one
    revises, followed back; `None` when this result is its own lineage's first."""
    statements: tuple[RecordedStatement, ...]


class LabelFacts(KnowledgeModel):
    """A label of the label list version, with the ontology terms that version links."""

    key: KeyName
    ontology_terms: tuple[AbsoluteIri, ...]


class RecordedRoute(KnowledgeModel):
    """How the host ran the turn: through an agent CLI or an API key on their PC."""

    kind: Literal["agent", "api_key"]
    name: ShortText
    """The agent ID or the API route ID on the host's PC."""
    requested_model: ShortText | None
    """`None` keeps the agent's default model."""


class RecordedPlacement(KnowledgeModel):
    """Where the step that made a result is placed: the Workflow version that places it itself
    and its key there, as module C recorded it (W-13)."""

    workflow: VersionRefText
    key: KeyName


class RecordedAgent(KnowledgeModel):
    """What the connector reported actually ran."""

    name: ShortText
    version: ShortText | None
    model: ShortText | None


class AgentGeneration(KnowledgeModel):
    """An agent turn produced the output."""

    kind: Literal["agent_turn"]
    turn_id: TurnIdText
    request_entry: EntryNumber
    result_entry: EntryNumber
    step_key: FlatStepKey | None
    workflow: VersionRefText | None
    step: VersionRefText | None
    prompt: VersionRefText | None
    content_version: CollectionVersionRefText
    corpus_version: CollectionVersionRefText | None
    subject: str | None
    """The Thread's subject: a document `VersionRef` or a `SegmentRef`."""
    references_read: tuple[str, ...]
    """Every version reference the turn's selectors and tools read, sorted."""
    input_entries: tuple[EntryNumber, ...]
    input_digest: JcsDigest
    route: RecordedRoute
    ran: RecordedAgent | None
    host: UserIdText
    connector_id: ConnectorIdText | None
    requested_by: UserIdText | None
    """The participant who asked for the turn; `None` when the runner requested it."""
    covered_message_authors: tuple[UserIdText, ...]
    requested_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    server_version: ShortText
    placement: RecordedPlacement | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """`None` in results recorded before W-13."""


class HumanGeneration(KnowledgeModel):
    """A participant confirmed or edited an output in a `review_output` step (W-11)."""

    kind: Literal["human_review"]
    step_request_entry: EntryNumber
    step_key: FlatStepKey
    step: VersionRefText
    reviewer: UserIdText
    reviewed_output: ResultKeyText | None
    placement: RecordedPlacement | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """`None` in results recorded before W-13."""
    """The exact result the step showed; older records name its original output entry."""


class CarriedForwardGeneration(KnowledgeModel):
    """A curator carried an accepted result across an exact source update (K-11)."""

    kind: Literal["carried_forward"] = "carried_forward"
    revises: ResultKeyText
    change_set_id: Annotated[str, parsed_by(ChangeSetId.parse)]
    impact: Literal["unchanged", "moved"]
    curator: UserIdText
    at: datetime
    note: Annotated[str, StringConstraints(max_length=2000)]


type Generation = Annotated[
    AgentGeneration | HumanGeneration | CarriedForwardGeneration, Field(discriminator="kind")
]


class ExtractionFacts(KnowledgeModel):
    """Everything recorded about one Thread output that is data (K-1)."""

    project_id: ProjectIdText
    thread_id: ThreadIdText
    """The Thread that owns the output entry."""
    output_entry: EntryNumber
    revision: Annotated[int, Field(ge=0)] = Field(default=0, exclude_if=lambda value: value == 0)
    recorded_at: datetime
    """The output entry's time."""
    document: VersionRefText
    documents: tuple[VersionRefText, ...] = Field(default=(), exclude_if=lambda value: not value)
    label_list: VersionRefText | None = None
    """The label list version of an annotation set; `None` for instance data."""
    annotations: tuple[RecordedAnnotation, ...] = ()
    labels: tuple[LabelFacts, ...] = ()
    """The labels the annotations use, sorted by key."""
    generation: Generation
    instance_data: InstanceDataFacts | None = None
    """Set instead of the label list and annotations for an ABox (K-9)."""

    @model_validator(mode="after")
    def _annotations_fit_their_sources(self) -> ExtractionFacts:
        if (self.instance_data is None) == (self.label_list is None):
            message = "a result is an annotation set with a label list, or instance data"
            raise ValueError(message)
        documents = {VersionRef.parse(value) for value in self.documents or (self.document,)}
        if self.documents and self.documents != tuple(sorted(set(self.documents))):
            message = "documents are sorted and distinct"
            raise ValueError(message)
        if self.instance_data is not None:
            for statement in self.instance_data.statements:
                for evidence in statement.evidence:
                    if SegmentRef.parse(evidence.segment).document not in documents:
                        message = "every evidence span belongs to the facts' document version"
                        raise ValueError(message)
            return self
        known = {label.key for label in self.labels}
        for annotation in self.annotations:
            if SegmentRef.parse(annotation.segment).document not in documents:
                message = "every annotation's segment belongs to the facts' document version"
                raise ValueError(message)
            if annotation.label not in known:
                message = f"label '{annotation.label}' has no label facts"
                raise ValueError(message)
        return self

    @property
    def source(self) -> ThreadEntryRef:
        return ThreadEntryRef(
            thread_id=ThreadId.parse(self.thread_id), entry_number=self.output_entry
        )

    @property
    def key(self) -> ResultKey:
        return ResultKey(self.source.thread_id, self.output_entry, self.revision)
