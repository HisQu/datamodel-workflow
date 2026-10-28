"""Strict captures, immutable proposal envelopes and their delivery state (CP-3/4)."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Final, Literal

from pydantic import AfterValidator, AwareDatetime, ConfigDict, Field, StringConstraints

from dmw.data.knowledge.domain.facts import AbsoluteIri, RecordedEvidence, RecordedStatement
from dmw.data.knowledge.domain.result_keys import ResultKeyText
from dmw.data.knowledge.domain.values import (
    DatasetIdText,
    Digest,
    ExportIdText,
    KnowledgeModel,
    ShortText,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, TypedIdentifier
from dmw.kernel.json_forms import JcsDigest, jcs_digest
from dmw.kernel.rdf import Quad
from dmw.kernel.reference_texts import (
    CollectionVersionRefText,
    ProjectIdText,
    ThreadEntryRefText,
    ThreadIdText,
    UserIdText,
    VersionRefText,
    parsed_by,
)
from dmw.kernel.state_machine import StateMachine, Transition


def _uuid(text: str) -> str:
    uuid.UUID(text)
    return text


CaptureId = Annotated[str, AfterValidator(_uuid)]


class CompanionProposalId(TypedIdentifier):
    __slots__ = ()


CompanionProposalIdText = Annotated[str, parsed_by(CompanionProposalId.parse)]
type ProposalRoute = Literal["instance_correction", "modelling"]
type UnsupportedReason = Literal[
    "ambiguous_target",
    "needs_evidence",
    "outside_form_graph",
    "blank_node",
    "unsupported_operation",
    "no_change",
    "mixed_edit",
    "unsupported_new_entity",
]


class CaptureActor(KnowledgeModel):
    model_config = ConfigDict(strict=True)
    issuer: AbsoluteIri
    subject: ShortText


class CompanionCapture(KnowledgeModel):
    model_config = ConfigDict(strict=True, serialize_by_alias=True)
    schema_id: Literal["dmw-companion-capture/1"] = Field(alias="schema")
    capture_id: CaptureId
    actor: CaptureActor
    captured_at: AwareDatetime
    marker_graph: AbsoluteIri
    repository: ShortText
    updates: Annotated[tuple[str, ...], Field(min_length=1)]
    software: Annotated[str, StringConstraints(pattern=r"^dmw-rs-gateway/[^\s]+$")]
    page: str | None


def payload_digest(capture: CompanionCapture) -> str:
    """Over every capture field. A capture holds only text, so RFC 8785 gives the bytes the
    stored digests were computed over."""
    return jcs_digest(capture.model_dump(mode="json", by_alias=True))


def updates_digest(capture: CompanionCapture) -> str:
    return jcs_digest(list(capture.updates))


class HumanBinding(KnowledgeModel):
    issuer: AbsoluteIri
    subject: ShortText
    user_id: UserIdText


class SubmittedBy(KnowledgeModel):
    app_id: ShortText
    software: ShortText


class BaseResult(KnowledgeModel):
    result_ref: ResultKeyText
    """The published member: a result, or one of its revisions (`…/r<n>`, K-11)."""
    assertion_graph: AbsoluteIri
    digest: Digest
    entity_root: ThreadEntryRefText
    entity_iris: tuple[AbsoluteIri, ...]


class CorrectedStatements(KnowledgeModel):
    """Module D's value for the instance-data answer; the API composes module C's type."""

    output_kind: Literal["instance_data"] = "instance_data"
    document: VersionRefText
    model: CollectionVersionRefText
    statements: tuple[RecordedStatement, ...]


class ProposalForm(KnowledgeModel):
    marker_graph: AbsoluteIri
    generator_version: str | None = None
    """None = not supplied. M3-6 will add a trusted source later: the generated forms
    will carry it."""


class CompanionProposal(KnowledgeModel):
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)
    schema_id: Literal["dmw-companion-proposal/1"] = Field(
        default="dmw-companion-proposal/1", alias="schema"
    )
    proposal_id: CompanionProposalIdText
    app_id: ShortText
    payload_digest: JcsDigest
    updates_digest: JcsDigest
    parent_proposal_id: CompanionProposalIdText | None = None
    expected_candidate_head: str | None = None
    project_id: ProjectIdText
    dataset_id: DatasetIdText
    publication_version: Annotated[int, Field(ge=1)]
    publication_digest: Digest
    export_record_id: ExportIdText
    target_id: ShortText
    base_results: tuple[BaseResult, ...]
    additions: tuple[Quad, ...]
    deletions: tuple[Quad, ...]
    preconditions: tuple[Quad, ...]
    human_binding: HumanBinding
    submitted_by: SubmittedBy
    delegation_ref: CaptureId
    captured_at: datetime
    received_at: datetime
    route: ProposalRoute
    corrected_statements: CorrectedStatements | None
    evidence: tuple[RecordedEvidence, ...]
    workflow_ref: VersionRefText | None = None
    step_ref: VersionRefText | None = None
    thread_id: ThreadIdText | None = None
    answer_ref: ThreadEntryRefText | None = None
    view: str | None
    form: ProposalForm
    field_paths: tuple[str, ...] = ()
    selection: str | None = None
    rationale: str | None = None
    edit_kind: ProposalRoute
    model_versions: tuple[CollectionVersionRefText, ...]
    shape_versions: tuple[VersionRefText, ...] = ()
    mapping_version: str
    generator_version: str | None = None
    """None = not supplied. M3-6 will add a trusted source later: the generated forms
    will carry it."""


class AdmissionState(StrEnum):
    RECORDED = "recorded"
    MODELLING_OPENING = "modelling_opening"
    DELIVERED = "delivered"
    DELIVERY_FAILED = "delivery_failed"
    ROUTED_TO_MODELLING = "routed_to_modelling"


class AdmissionEvent(StrEnum):
    DELIVER = "deliver"
    FAIL = "fail"
    OPEN_MODELLING = "open_modelling"
    ROUTE_TO_MODELLING = "route_to_modelling"


ADMISSION_STATE_MACHINE: Final = StateMachine(
    name="companion_admission",
    transitions=[
        Transition(AdmissionState.RECORDED, AdmissionEvent.DELIVER, AdmissionState.DELIVERED),
        Transition(AdmissionState.RECORDED, AdmissionEvent.FAIL, AdmissionState.DELIVERY_FAILED),
        Transition(
            AdmissionState.DELIVERY_FAILED, AdmissionEvent.DELIVER, AdmissionState.DELIVERED
        ),
        Transition(
            AdmissionState.RECORDED,
            AdmissionEvent.OPEN_MODELLING,
            AdmissionState.MODELLING_OPENING,
        ),
        Transition(
            AdmissionState.MODELLING_OPENING, AdmissionEvent.FAIL, AdmissionState.DELIVERY_FAILED
        ),
        Transition(
            AdmissionState.MODELLING_OPENING,
            AdmissionEvent.ROUTE_TO_MODELLING,
            AdmissionState.ROUTED_TO_MODELLING,
        ),
    ],
)
REPLAYABLE_ADMISSION_EVENTS: Final = frozenset(AdmissionEvent) - {AdmissionEvent.OPEN_MODELLING}
"""Events whose repeat with the same facts finds them recorded and succeeds. Opening modelling
is won by one caller alone, who then calls module B (CP-12.5)."""


class Admission(KnowledgeModel):
    proposal: CompanionProposal
    state: AdmissionState = AdmissionState.RECORDED
    answer_ref: ThreadEntryRefText | None = None
    delivery_failure: str | None = None
    modelling_entry_ref: ThreadEntryRefText | None = None
    modelling_client_key: str | None = None
    change_set_id: Annotated[str, parsed_by(ChangeSetId.parse)] | None = None

    def after(
        self,
        event: AdmissionEvent,
        *,
        answer_ref: str | None = None,
        failure: str | None = None,
        modelling_entry_ref: str | None = None,
        change_set_id: str | None = None,
    ) -> Admission:
        """The admission once `event` recorded these facts; `illegal_state_transition` if
        the machine allows no such event. The modelling entry and change set, once known, stay."""
        return self.model_copy(
            update={
                "state": ADMISSION_STATE_MACHINE.apply(self.state, event),
                "answer_ref": answer_ref,
                "delivery_failure": failure,
                "modelling_entry_ref": modelling_entry_ref or self.modelling_entry_ref,
                "change_set_id": change_set_id or self.change_set_id,
            }
        )


def same_capture(admission: Admission, digest: str) -> Admission:
    """`admission`, if it was made from capture bytes with this digest; else `capture_conflict`."""
    if admission.proposal.payload_digest != digest:
        raise DmwError(
            ErrorCode.CAPTURE_CONFLICT,
            "This capture ID already names different capture bytes.",
        )
    return admission
