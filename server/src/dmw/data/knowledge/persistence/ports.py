"""Ports for the app records of knowledge data: what lives in the record store, not in Git
or the graph store.

The records are the authority: extraction results with their curation decisions, datasets,
their immutable versions, exports, ResearchSpace publications and companion admissions. The
graph store's copy is rebuilt from them (K-6). Each operation takes and returns D's domain
records; how a store encodes them is its adapter's business. Times read back equal to what was
written at the millisecond (`domain/values.py`, `recorded_time`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.data.knowledge.companion_admissions.models import Admission, AdmissionEvent
    from dmw.data.knowledge.domain.curation import (
        AcceptanceSubject,
        CurationDecision,
        CurationState,
        ExtractionRecord,
    )
    from dmw.data.knowledge.domain.datasets import DatasetMetadata, DatasetRecord, DatasetVersion
    from dmw.data.knowledge.domain.exports import ExportEvent, ExportRecord, ExportState
    from dmw.data.knowledge.domain.reading_round_changes import RoundRule
    from dmw.data.knowledge.domain.reading_rounds import (
        DocumentReading,
        ReadingRound,
        RoundRerun,
        StagedReading,
        StatementVerdict,
    )
    from dmw.data.knowledge.domain.result_keys import ResultReference
    from dmw.data.knowledge.domain.values import CurationDecisionId, DatasetId
    from dmw.data.knowledge.researchspace.domain import Publication, PublicationEvent
    from dmw.kernel.ids import ItemId, ProjectId, ThreadId


class ExtractionRecords(Protocol):
    """Extraction results, one per output entry (K-1). Facts and digests never change."""

    async def insert(self, record: ExtractionRecord) -> bool:
        """True if written; false if a result for the same output entry exists, which stays
        as it is."""
        ...

    async def find(self, source: ResultReference) -> ExtractionRecord | None: ...

    async def find_by_decision(
        self, decision_id: CurationDecisionId
    ) -> ExtractionRecord | None: ...

    async def find_many(self, sources: Sequence[ResultReference]) -> list[ExtractionRecord]:
        """The results that exist of `sources`, by key."""
        ...

    async def list_of_project(
        self,
        project_id: ProjectId,
        *,
        state: CurationState | None,
        limit: int | None,
        instance_data_only: bool = False,
        unclaimed: bool = False,
    ) -> list[ExtractionRecord]:
        """The project's results (in `state`, if given; with `unclaimed`, only those no
        acceptance step asked for yet), newest first."""
        ...

    async def list_of_document(
        self, project_id: ProjectId, document_id: ItemId, *, limit: int | None
    ) -> list[ExtractionRecord]:
        """The project's results on any version of the document, newest first."""
        ...

    async def list_of_lineage(self, project_id: ProjectId, lineage: str) -> list[ExtractionRecord]:
        """The project's results of one lineage, its first result and its revisions, oldest
        first: a lineage never holds another project's result, whatever a record names."""
        ...

    async def list_of_threads(
        self, project_id: ProjectId, thread_ids: Sequence[ThreadId]
    ) -> list[ExtractionRecord]:
        """The project's results these Threads' entries recorded, oldest first."""
        ...

    async def delete(self, sources: Sequence[ResultReference]) -> None:
        """Remove these results with their decisions; one already gone is no error. Only an
        erasure of the Runs that recorded them deletes a result (F158 part 3)."""
        ...

    async def claim_acceptance(
        self, source: ResultReference, subject: AcceptanceSubject
    ) -> AcceptanceSubject | None:
        """Claim the step that decides the result, unless one did first: the subject that
        holds, or `None` if no result has this key."""
        ...

    async def decide(
        self, record: ExtractionRecord, decision: CurationDecision
    ) -> ExtractionRecord:
        """Move the result along the curation machine by `decision` and append it, in one
        write: never a decision without its state, nor a state without its decision. Of two
        decisions read from the same state one wins; the other, and an event the machine does
        not allow, is `illegal_state_transition` with nothing changed."""
        ...


class DatasetRecords(Protocol):
    async def insert(self, record: DatasetRecord) -> None:
        """Store a new dataset; `resource_already_exists` if its ID is taken."""
        ...

    async def find(self, dataset_id: DatasetId) -> DatasetRecord | None: ...

    async def list_of_project(self, project_id: ProjectId) -> list[DatasetRecord]:
        """Most recently updated first."""
        ...

    async def update_metadata(
        self, dataset_id: DatasetId, metadata: DatasetMetadata, at: datetime
    ) -> DatasetRecord | None:
        """The dataset with its new metadata; `None` if there is no such dataset."""
        ...

    async def note_version(self, dataset_id: DatasetId, number: int, at: datetime) -> None:
        """Move the dataset's latest version forward to `number`; never back."""
        ...


class DatasetVersionRecords(Protocol):
    """Immutable versions. Inserting one is the commit point of a release (invariant 4)."""

    async def insert(self, version: DatasetVersion) -> bool:
        """True if written; false if the dataset already has a version with this number, so
        of two writers of one number exactly one wins."""
        ...

    async def find(self, dataset_id: DatasetId, number: int) -> DatasetVersion | None: ...

    async def latest_number(self, dataset_id: DatasetId) -> int:
        """The highest version number; 0 if the dataset has none."""
        ...

    async def holding(self, sources: Sequence[ResultReference]) -> list[DatasetVersion]:
        """Every version, of any dataset, that has one of these results as a member."""
        ...

    async def list_of(self, dataset_id: DatasetId) -> list[DatasetVersion]:
        """Newest first."""
        ...


class ExportRecords(Protocol):
    async def insert(self, record: ExportRecord) -> None:
        """Store a new export; `resource_already_exists` if its ID is taken."""
        ...

    async def list_of(self, dataset_id: DatasetId, number: int) -> list[ExportRecord]:
        """The version's exports, newest first."""
        ...

    async def succeeded_of_dataset(self, dataset_id: DatasetId) -> list[ExportRecord]:
        """The dataset's successful exports to any target, newest first."""
        ...

    async def list_in_state(self, state: ExportState) -> list[ExportRecord]:
        """Oldest first."""
        ...

    async def transition(
        self, record: ExportRecord, event: ExportEvent, changed: ExportRecord
    ) -> ExportRecord:
        """Store `changed`, whose state is where `event` leads from the record's, if the stored
        state is still the record's. Of two writers from one state one wins; the other is
        `illegal_state_transition` with nothing changed."""
        ...


class PublicationRecords(Protocol):
    """ResearchSpace publications (K-13)."""

    async def insert(self, record: Publication) -> None:
        """Store a new publication; `resource_already_exists` if its ID is taken."""
        ...

    async def latest_published(self, project_id: ProjectId) -> Publication | None:
        """The project's live release: its newest finished publication."""
        ...

    async def list_of_version(self, dataset_id: DatasetId, number: int) -> list[Publication]:
        """Newest first."""
        ...

    async def list_of_project(self, project_id: ProjectId) -> list[Publication]:
        """Newest first."""
        ...

    async def list_open(self) -> list[Publication]:
        """Publications not yet published or failed, oldest first."""
        ...

    async def transition(
        self, record: Publication, event: PublicationEvent, changed: Publication
    ) -> Publication:
        """As `ExportRecords.transition`, along the publication machine."""
        ...


class AdmissionRecords(Protocol):
    """Companion admissions (CP-5): one per app and capture, and their pending delivery."""

    async def insert(self, admission: Admission) -> Admission:
        """Store a new admission and return it; if the app's capture has one already, return
        that one unchanged."""
        ...

    async def find(self, app_id: str, capture_id: str) -> Admission | None: ...

    async def pending(self) -> tuple[Admission, ...]:
        """Admissions still to deliver or to open modelling for."""
        ...

    async def of_lineage(
        self, app_id: str, project_id: ProjectId, entity_root: str
    ) -> tuple[Admission, ...]:
        """The app's admissions on one entity, newest first."""
        ...

    async def transition(
        self, admission: Admission, event: AdmissionEvent, changed: Admission
    ) -> Admission:
        """Store `changed` (`Admission.after`) if the stored admission is still in the
        admission's state. If another write came first and left exactly `changed`, that is a
        replay and returns it, unless `event` is one only one caller may win
        (`REPLAYABLE_ADMISSION_EVENTS`); otherwise `illegal_state_transition`."""
        ...


class ReadingRoundRecords(Protocol):
    """Reading rounds, one per round (`domain/reading_rounds.py`)."""

    async def insert(self, reading_round: ReadingRound) -> None: ...

    async def find(self, round_id: str) -> ReadingRound | None: ...

    async def of_person(self, project_id: str, person: str | None) -> list[ReadingRound]:
        """The project's rounds `person` leads or reads in, or all with `None`, newest first;
        none deleted."""
        ...

    async def change(self, round_id: str, rule: RoundRule) -> ReadingRound:
        """The one way a stored round changes, reruns apart: `rule` applied to it as it is now,
        stored only if its state, leads and documents are still what the rule read. If another
        change came first, the rule is applied once more to what that left; then
        `illegal_state_transition`. What the rule refuses changes nothing."""
        ...

    async def upgrade_stored(self) -> int:
        """Rewrite the rounds stored in a former shape in today's, at start; how many."""
        ...

    async def add_rerun(self, round_id: str, rerun: RoundRerun) -> bool:
        """Add one of the lead's reruns to the round, after the ones there; false if a rerun
        took the same staged items already."""
        ...


class PersonalReadingRecords[ValueT](Protocol):
    """One annotator's records in a round: verdicts by statement, or readings by item. A
    record for the same unit replaces the one stored."""

    async def store(self, value: ValueT) -> None: ...

    async def list_for(self, round_id: str, annotator: str | None) -> list[ValueT]:
        """The round's records, of one annotator or of all."""
        ...

    async def remove(self, value: ValueT) -> None:
        """Remove the record stored for this value's unit; none stored is no error."""
        ...


class KnowledgeRecords(Protocol):
    """All record stores of knowledge data, and their one-time setup."""

    @property
    def reading_rounds(self) -> ReadingRoundRecords: ...

    @property
    def reading_verdicts(self) -> PersonalReadingRecords[StatementVerdict]: ...

    @property
    def readings(self) -> PersonalReadingRecords[DocumentReading]: ...

    @property
    def staged_readings(self) -> PersonalReadingRecords[StagedReading]: ...

    @property
    def extractions(self) -> ExtractionRecords: ...

    @property
    def datasets(self) -> DatasetRecords: ...

    @property
    def versions(self) -> DatasetVersionRecords: ...

    @property
    def exports(self) -> ExportRecords: ...

    @property
    def publications(self) -> PublicationRecords: ...

    @property
    def admissions(self) -> AdmissionRecords: ...

    async def ensure_ready(self) -> None:
        """Prepare storage (indexes) once; cheap after the first call."""
        ...

    def report_size(self, report: dict[str, object]) -> int:
        """The bytes a release's check report takes in its dataset version's record, as
        `data.knowledge.maximum_check_report_bytes` counts them (`ReportLimits`). No I/O."""
        ...
