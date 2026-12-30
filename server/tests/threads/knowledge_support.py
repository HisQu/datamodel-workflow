"""Module D's extraction results for module C's tests (K-2), and accepted instance data on
RG's scale. Fictional facts only."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from dmw.data import (
    AcceptanceSubject,
    AcceptedInstanceData,
    AcceptedStatement,
    BulkMark,
    CurationDecision,
    CurationDecisionId,
    CurationDecisionKind,
    CurationState,
    DecidedExtraction,
    ExtractionRecord,
    GraphDigests,
    RecordedExtraction,
    bulk_refusal,
    replay_refusal,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data import ExtractionFacts, ResultReference
    from dmw.kernel.checks import ReasoningProfile
    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.kernel.refs import VersionRef


@dataclass
class FakeKnowledgeIntake:
    """Module D's extraction results: notes the facts module C hands over (K-2)."""

    recorded: list[ExtractionFacts] = field(default_factory=list)
    accepted: AcceptedInstanceData = field(
        default_factory=lambda: AcceptedInstanceData(results=(), statements=())
    )
    """What `accepted_instance_data` answers, for every project."""
    asked_documents: list[VersionRef | None] = field(default_factory=list)
    """The document version each `accepted_instance_data` call named, `None` for a project."""
    asked_projects: list[ProjectId] = field(default_factory=list)
    """The project each of those calls named."""
    subjects: dict[str, AcceptanceSubject] = field(default_factory=dict)
    """Each result's acceptance step, by result key, once claimed."""
    decided: dict[str, CurationDecision] = field(default_factory=dict)
    """Each result's decision, as module D records it."""
    lineages: dict[str, list[ExtractionRecord]] = field(default_factory=dict)
    """Other records of a result's lineage, by its key; none unless a test adds them."""
    failing_checks: set[str] = field(default_factory=set)
    """Results whose checks block their acceptance, by result key."""
    checked: list[tuple[str, ...]] = field(default_factory=list)
    """The result keys of each `require_checks_pass` call, in order."""

    async def record(self, facts: ExtractionFacts) -> RecordedExtraction:
        self.recorded.append(facts)
        return RecordedExtraction(record=_proposed(facts), created=True)

    async def view(self, source: ResultReference) -> ExtractionRecord:
        for facts in self.recorded:
            if str(facts.key) == str(source):
                decided = self.decided.get(str(source))
                state = (
                    CurationState.PROPOSED
                    if decided is None
                    else CurationState.ACCEPTED
                    if decided.kind is CurationDecisionKind.ACCEPT
                    else CurationState.REJECTED
                )
                return _proposed(facts).model_copy(
                    update={
                        "state": state,
                        "decisions": () if decided is None else (decided,),
                        "acceptance_subject": self.subjects.get(str(source)),
                    }
                )
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No extraction result.",
            details={"resource_kind": "extraction"},
        )

    async def lineage(self, source: ResultReference) -> list[ExtractionRecord]:
        """The result and the other records `lineages` gives its lineage."""
        return [await self.view(source), *self.lineages.get(str(source), ())]

    async def claim_acceptance(
        self, source: ResultReference, *, thread_id: ThreadId, step_key: str
    ) -> AcceptanceSubject:
        await self.view(source)
        return self.subjects.setdefault(
            str(source),
            AcceptanceSubject(
                thread_id=str(thread_id), step_key=step_key, claimed_at=datetime.now(UTC)
            ),
        )

    async def require_checks_pass(
        self,
        sources: Sequence[ResultReference],
        *,
        answer_key: str | None = None,
        reasoning_profile: ReasoningProfile | None = None,
    ) -> None:
        """Module D's acceptance checks, as `failing_checks` says; the real ones are
        tested with module B's checker (tests/content/acceptance)."""
        del reasoning_profile
        keys = tuple(str(source) for source in sources)
        decisions = [self.decided.get(key) for key in keys]
        if answer_key is not None and all(
            decision is not None and decision.answer_key == answer_key for decision in decisions
        ):
            return
        self.checked.append(keys)
        if self.failing_checks & set(keys):
            raise DmwError(
                ErrorCode.ACCEPTANCE_BLOCKED_BY_CHECKS,
                "This result fails its checks: correct it, or reject it.",
                details={"status": "fail", "extractions": list(keys), "problems": []},
            )

    async def decide(
        self,
        source: ResultReference,
        *,
        kind: CurationDecisionKind,
        comment: str,
        curator: UserId,
        answer_key: str | None = None,
        bulk: BulkMark | None = None,
    ) -> DecidedExtraction:
        """Module D's decision: once per answer key; with `bulk`, only while D's own rule
        lets the result go with others, read from its lineage right before the write."""
        earlier = self.decided.get(str(source))
        if (
            earlier is not None
            and earlier.answer_key == answer_key
            and bulk is not None
            and (refusal := replay_refusal(earlier, bulk)) is not None
        ):
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "Decided apart from this decision.",
                details={"refusal": refusal.value},
            )
        if earlier is None or earlier.answer_key != answer_key:
            if earlier is not None:
                raise DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "Decided before.")
            record = await self.view(source)
            if bulk is not None and (refusal := bulk_refusal(record, await self.lineage(source))):
                raise DmwError(
                    ErrorCode.ILLEGAL_STATE_TRANSITION,
                    "It may no longer go with the others.",
                    details={"refusal": refusal.value},
                )
            self.decided[str(source)] = CurationDecision(
                decision_id=str(CurationDecisionId.generate()),
                extraction=str(source),
                kind=kind,
                curator=str(curator),
                comment=comment,
                at=datetime.now(UTC),
                answer_key=answer_key,
                bulk=bulk,
            )
        return DecidedExtraction(await self.view(source))

    async def accepted_instance_data(
        self, project_id: ProjectId, document: VersionRef | None = None
    ) -> AcceptedInstanceData:
        self.asked_projects.append(project_id)
        self.asked_documents.append(document)
        return self.accepted

    async def accepted_statement(self, reference: str, document: VersionRef | None) -> str:
        del document
        for statement in self.accepted.statements:
            if statement.reference == reference:
                return statement.n_triples
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No such statement of instance data.",
            details={"resource_kind": "statement"},
        )


def _proposed(facts: ExtractionFacts) -> ExtractionRecord:
    return ExtractionRecord(
        facts=facts,
        state=CurationState.PROPOSED,
        digests=GraphDigests(
            mapping_version="dmw-provenance@1",
            assertion="sha256:" + "0" * 64,
            provenance="sha256:" + "0" * 64,
            quads=0,
        ),
        recorded_at=facts.recorded_at,
        decisions=(),
    )


RG_RESULT: Final = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bd5#41"
"""A fictional accepted result on RG's scale."""
_ID: Final = "https://dmw.example.invalid/id/extractions/0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bd5/41"
_OA: Final = "http://www.w3.org/ns/oa#"
_RDF: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
_INTEGER: Final = "<http://www.w3.org/2001/XMLSchema#nonNegativeInteger>"
_SEGMENTS: Final = "https://dmw.example.invalid/id/segments/rg/10300058/entry.1"


def rg_sized(count: int) -> AcceptedInstanceData:
    """`count` statements of one result, shaped and sized as RG's accepted ones are (K-9;
    result #41 had 15 at 8,169 bytes each, the demo's entry 38): an annotation, two targets
    with position and quote, three triples, each reified. Fictional IRIs and text."""
    statements: list[AcceptedStatement] = []
    for number in range(1, count + 1):
        node = f"<{_ID}/statements/{number}>"
        lines = [
            f"{node} <{_RDF}type> <{_OA}Annotation> .",
            f"{node} <{_RDF}type> <https://dmw.example.invalid/core#Assertion> .",
            f"{node} <{_OA}motivatedBy> <{_OA}describing> .",
        ]
        for index in range(1, 3):
            target = f"<{_ID}/statements/{number}/targets/{index}"
            quote = f"Odo Fabelmann prov. de par. eccl. Sonstwo vac. per ob. Imme {number}.{index}"
            lines += [
                f"{node} <{_OA}hasTarget> {target}> .",
                f"{node} <https://dmw.example.invalid/core#source> {target}> .",
                f"{target}> <{_RDF}type> <{_OA}SpecificResource> .",
                f"{target}> <{_RDF}type> <https://dmw.example.invalid/core#Fragment> .",
                f"{target}> <{_OA}hasSource> <{_SEGMENTS}/subentry.{index}> .",
                f"{target}> <{_OA}hasSelector> {target}/position> .",
                f"{target}> <{_OA}hasSelector> {target}/quote> .",
                f"{target}/position> <{_RDF}type> <{_OA}TextPositionSelector> .",
                f'{target}/position> <{_OA}start> "{index * 40}"^^{_INTEGER} .',
                f'{target}/position> <{_OA}end> "{index * 40 + 37}"^^{_INTEGER} .',
                f"{target}/quote> <{_RDF}type> <{_OA}TextQuoteSelector> .",
                f'{target}/quote> <{_OA}exact> "{quote}" .',
            ]
        for index in range(1, 4):
            subject = f"<{_ID}/entities/event-{number}>"
            predicate = f"<https://hisqu.de/rgo#participant{index}>"
            value = f"<{_ID}/entities/person-{number}-{index}>"
            triple = f"<{_ID}/statements/{number}/triples/{index}>"
            lines += [
                f"{subject} {predicate} {value} .",
                f"{triple} <{_RDF}type> <{_RDF}Statement> .",
                f"{triple} <{_RDF}subject> {subject} .",
                f"{triple} <{_RDF}predicate> {predicate} .",
                f"{triple} <{_RDF}object> {value} .",
                f"{triple} <http://purl.org/dc/terms/isPartOf> {node} .",
            ]
        statements.append(
            AcceptedStatement(
                reference=f"{RG_RESULT}/statements/{number}",
                n_triples="".join(sorted(f"{line}\n" for line in lines)),
            )
        )
    return AcceptedInstanceData(results=(RG_RESULT,), statements=tuple(statements))
