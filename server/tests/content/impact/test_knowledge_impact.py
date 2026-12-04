"""M3-3 through B's real classifier and D's records. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.api.knowledge_impact import KnowledgeImpact
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.public.reviews import (
    ImpactAcknowledgement,
    ImpactDecisionKind,
    ImpactDecisionRequest,
)
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.content.services.corpus.impact import ImpactReportService
from dmw.data import (
    CarriedAnchor,
    CarriedForwardGeneration,
    CurationDecisionKind,
    CurationState,
    DatasetId,
    DatasetMetadata,
    ExtractionIri,
    InstanceDataFacts,
    PackageFormat,
    RecordedAnnotation,
    RecordedEvidence,
    RecordedStatement,
    ResultKey,
    evidence_spans,
    named_triples,
)
from dmw.kernel.anchor_impact import AnchorImpact
from dmw.kernel.dmw_terms import CARRY_FORWARD, ProvenanceRole
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import DCTERMS, PROV
from dmw.kernel.refs import SegmentRef
from tests.content.corpus.test_corpus_segment_changes import NEW_TEXT, OLD_TEXT, PROVENANCE
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.curation_support import new_dataset, next_version

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content import ContentModule
    from dmw.content.public.services import CorpusChangeSetView, ImpactReport
    from dmw.data import ExtractionFacts, KnowledgeData
    from dmw.data.knowledge.services.extractions import Extractions, RecordedExtraction
    from dmw.kernel.refs import GitObjectId, VersionRef

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]
ACTOR = UserId.generate()
PROJECT = ProjectId.parse(fictional.PROJECT)


async def _sources(
    content: ContentModule, new_text: str = NEW_TEXT
) -> tuple[CorpusChangeSetView, VersionRef, VersionRef]:
    corpus = await content.corpora.create_corpus(
        project_id=PROJECT,
        name="Fictional register",
        segmentation=REGISTER_SEGMENTATION,
        actor=ACTOR,
    )
    untouched = CorpusImportRecord(key="untouched", text="Register.\n1. Other.")
    await content.corpora.import_documents(
        corpus_id=corpus.record.collection_id,
        actor=ACTOR,
        expected_version=None,
        request=CorpusImportRequest(
            (CorpusImportRecord(key="changes", text=OLD_TEXT), untouched),
            ImportMode.REPLACE_ALL,
            None,
        ),
    )
    view = await content.corpus_change_sets.propose_import(
        corpus_id=corpus.record.collection_id,
        actor=ACTOR,
        title="Update fictional source",
        request=CorpusImportRequest(
            (CorpusImportRecord(key="changes", text=new_text), untouched),
            ImportMode.REPLACE_ALL,
            None,
        ),
        origin=ChangeSetOrigin(()),
        provenance=PROVENANCE,
    )
    assert view is not None
    changed = next(d for d in view.documents if d.key == "changes")
    assert changed.old_reference is not None
    listing = await content.corpora.list_documents(
        await content.corpora.latest_version(corpus.record.collection_id), offset=0, limit=20
    )
    other = next(d.reference for d in listing.documents if d.key == "untouched")
    return view, changed.old_reference, other


async def _facts(
    content: ContentModule, document: VersionRef, path: str, quote: str, entry: int
) -> ExtractionFacts:
    opened = await content.corpora.open_document(document)
    start = opened.document.text.index(quote)
    span = RecordedAnnotation(
        segment=f"{document}#{path}",
        start=start,
        end=start + len(quote),
        quote=quote,
        label="person",
        note="",
    )
    return fictional.agent_facts(output_entry=entry).model_copy(
        update={
            "document": str(document),
            "annotations": (span,),
        }
    )


async def _accept(knowledge: KnowledgeData, facts: ExtractionFacts) -> None:
    await knowledge.extractions.record(facts)
    await knowledge.extractions.decide(
        facts.key, kind=CurationDecisionKind.ACCEPT, comment="", curator=ACTOR
    )


async def test_real_impact_bulk_revisions_withdrawal_and_immutable_release(
    content_module: ContentModule,
    knowledge: KnowledgeData,
) -> None:
    content = content_module
    view, old, untouched = await _sources(content)
    changed = await _facts(content, old, "subentry.1", "Granted.", 7)
    easy = await _facts(content, old, "subentry.2", "Unchanged.", 17)
    absent = await _facts(content, untouched, "subentry.1", "Other.", 27)
    instance = easy.model_copy(
        update={
            "output_entry": 37,
            "label_list": None,
            "annotations": (),
            "documents": tuple(sorted((str(old), str(untouched)))),
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                statements=(
                    RecordedStatement(
                        triples=('<urn:dmw:entity:ada> <https://example.invalid/name> "Ada" .',),
                        evidence=tuple(
                            RecordedEvidence(
                                segment=a.segment, start=a.start, end=a.end, quote=a.quote
                            )
                            for a in (easy.annotations[0], absent.annotations[0])
                        ),
                        note="",
                    ),
                ),
            ),
        }
    )
    mixed = easy.model_copy(
        update={"output_entry": 47, "annotations": (easy.annotations[0], changed.annotations[0])}
    )
    for facts in (changed, easy, absent, instance, mixed):
        await _accept(knowledge, facts)
    content.impact.add_source(KnowledgeImpact(knowledge, content))
    report = await content.impact.report(view.record.change_set_id)
    impacts = {f.dependent.identifier: f.impact for f in report.findings}
    assert impacts[str(changed.key) + "~0"] is AnchorImpact.CHANGED
    assert impacts[str(easy.key) + "~0"] is AnchorImpact.UNCHANGED
    assert not any(key.startswith(str(absent.key)) for key in impacts)
    assert str(instance.key) + "~0" in impacts
    assert str(instance.key) + "~1" not in impacts
    dataset = await new_dataset(
        knowledge,
        PROJECT,
        DatasetMetadata(title="Fictional release", description="", licence="CC0-1.0", keywords=()),
        ACTOR,
    )
    version = await next_version(
        knowledge,
        DatasetId.parse(dataset.dataset_id),
        members=[changed.key, easy.key],
        expected_latest_version=0,
        actor=ACTOR,
    )
    before = await knowledge.datasets.package(version, PackageFormat.N_QUADS)
    await content.corpus_change_sets.merge(
        view.record.change_set_id,
        reviewed_head=view.head,
        actor=ACTOR,
        reason="Inspected.",
        impact_acknowledgement=ImpactAcknowledgement("Review changed evidence next."),
    )
    bulk = await content.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
    assert not any(d.identifier.startswith(str(mixed.key)) for d in bulk)
    mixed_findings = [
        f
        for f in (await content.impact.report(view.record.change_set_id)).findings
        if f.dependent.identifier.startswith(str(mixed.key))
    ]
    assert all(f.decision is None for f in mixed_findings)
    revised = await knowledge.extractions.view(ResultKey(easy.source.thread_id, 17, 1))
    assert revised.state is CurationState.PROPOSED
    assert revised.facts.generation.kind == "carried_forward"
    assert revised.facts.document != easy.document
    assert revised.facts.source == easy.source
    candidates = await knowledge.extractions.list_of_project(PROJECT, state=CurationState.PROPOSED)
    assert all(r.facts.output_entry != 47 for r in candidates)
    revised_instance = await knowledge.extractions.view(ResultKey(instance.source.thread_id, 37, 1))
    assert named_triples(instance, knowledge.iris) == named_triples(
        revised_instance.facts, knowledge.iris
    )
    assert evidence_spans(revised_instance.facts)[1] == evidence_spans(instance)[1]
    await content.impact.decide(
        view.record.change_set_id,
        [ImpactDecisionRequest(str(changed.key) + "~0", ImpactDecisionKind.RE_REVIEW)],
        ACTOR,
    )
    await content.impact.decide(
        view.record.change_set_id,
        [
            ImpactDecisionRequest(
                str(mixed.key) + "~1", ImpactDecisionKind.WITHDRAW, "Source no longer supports it."
            )
        ],
        ACTOR,
    )
    assert (await knowledge.extractions.view(mixed.key)).state is CurationState.WITHDRAWN
    assert (await knowledge.extractions.view(changed.key)).state is CurationState.ACCEPTED
    assert await knowledge.datasets.package(version, PackageFormat.N_QUADS) == before
    report = await content.impact.report(view.record.change_set_id)
    assert all(f.decision is not None for f in report.findings)
    with pytest.raises(DmwError):
        await knowledge.extractions.decide(
            easy.key, kind=CurationDecisionKind.WITHDRAW, comment="", curator=ACTOR
        )
    await knowledge.extractions.decide(
        easy.key, kind=CurationDecisionKind.WITHDRAW, comment="Withdraw original.", curator=ACTOR
    )
    assert await knowledge.datasets.package(version, PackageFormat.N_QUADS) == before
    with pytest.raises(DmwError):
        await next_version(
            knowledge,
            DatasetId.parse(dataset.dataset_id),
            members=[easy.key],
            expected_latest_version=1,
            actor=ACTOR,
        )


async def test_moved_quote_offsets_provenance_and_revision_lineage(
    content_module: ContentModule,
    knowledge: KnowledgeData,
) -> None:

    text = OLD_TEXT.replace("1. Granted.", "1. Newly Granted.")
    view, old, _ = await _sources(content_module, text)
    facts = await _facts(content_module, old, "subentry.1", "Granted.", 7)
    await _accept(knowledge, facts)
    content_module.impact.add_source(KnowledgeImpact(knowledge, content_module))
    report = await content_module.impact.report(view.record.change_set_id)
    assert report.findings[0].impact is AnchorImpact.MOVED
    await content_module.corpus_change_sets.merge(
        view.record.change_set_id,
        reviewed_head=view.head,
        actor=ACTOR,
        reason="Inspected.",
    )
    await content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
    revision = await knowledge.extractions.view(ResultKey(facts.source.thread_id, 7, 1))
    span = revision.facts.annotations[0]
    assert span.start == text.index("Granted.")
    assert span.end == span.start + len(span.quote)
    iris = knowledge.iris
    result = iris.extraction(revision.facts.key)
    assert result.value.endswith("/7/revisions/1")
    resolved = iris.resolve(f"extractions/{facts.thread_id}/7/revisions/1/provenance")
    assert isinstance(resolved, ExtractionIri)
    assert resolved.source == revision.facts.key
    provenance = knowledge.extractions.graphs(revision).provenance
    assert any(
        q.subject == result
        and q.predicate == PROV["wasRevisionOf"]
        and q.object == iris.extraction(facts.key)
        for q in provenance
    )
    activity = result.child("carry-forward")
    assert any(
        q.subject == activity and q.predicate == DCTERMS["type"] and q.object == CARRY_FORWARD
        for q in provenance
    )
    assert any(
        q.predicate == PROV["hadRole"] and q.object == ProvenanceRole.CURATOR.iri
        for q in provenance
    )
    assert any(q.object == Literal(str(view.record.change_set_id)) for q in provenance)
    # A second proposal based on the original becomes stale once the first is merged.
    generation = revision.facts.generation
    assert isinstance(generation, CarriedForwardGeneration)
    second = await knowledge.extractions.carry_forward(
        str(facts.key),
        {
            0: CarriedAnchor(SegmentRef.parse(span.segment), span.start, span.end),
        },
        generation.model_copy(update={"change_set_id": str(ChangeSetId.generate())}),
    )
    assert second.record.facts.revision == 2
    await knowledge.extractions.decide(
        revision.facts.key, kind=CurationDecisionKind.ACCEPT, comment="", curator=ACTOR
    )
    with pytest.raises(DmwError):
        await knowledge.extractions.decide(
            second.record.facts.key, kind=CurationDecisionKind.ACCEPT, comment="", curator=ACTOR
        )


async def test_interrupted_carry_forward_repeats_without_missing_or_duplicate_revisions(
    content_module: ContentModule, knowledge: KnowledgeData, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: C6 records applied revisions only; repeating interrupted work converges."""
    view, old, _ = await _sources(content_module)
    facts = [await _facts(content_module, old, "subentry.2", "Unchanged.", i) for i in (17, 27)]
    for fact in facts:
        await _accept(knowledge, fact)
    content_module.impact.add_source(KnowledgeImpact(knowledge, content_module))
    await content_module.corpus_change_sets.merge(
        view.record.change_set_id, reviewed_head=view.head, actor=ACTOR, reason="Inspected."
    )
    original = type(knowledge.extractions).carry_forward
    interrupted = False

    async def interrupt_after_revision(
        service: Extractions,
        result_key: str,
        anchors: Mapping[int, CarriedAnchor],
        meta: CarriedForwardGeneration,
    ) -> RecordedExtraction:
        nonlocal interrupted
        result = await original(service, result_key, anchors, meta)
        if not interrupted:
            interrupted = True
            message = "Injected interruption after the first carried revision"
            raise RuntimeError(message)
        return result

    monkeypatch.setattr(type(knowledge.extractions), "carry_forward", interrupt_after_revision)
    with pytest.raises(RuntimeError, match="Injected interruption"):
        await content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
    report = await content_module.impact.report(view.record.change_set_id)
    assert all(f.decision is None for f in report.findings), (
        "unfinished applications are not recorded"
    )
    await content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
    proposed = await knowledge.extractions.list_of_project(PROJECT, state=CurationState.PROPOSED)
    assert {str(r.facts.key) for r in proposed} == {
        str(ResultKey(f.source.thread_id, f.source.entry_number, 1)) for f in facts
    }
    report = await content_module.impact.report(view.record.change_set_id)
    assert len(report.findings) == 2
    assert all(f.decision is not None for f in report.findings)


async def test_manual_per_anchor_carries_remain_staged_until_complete(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """Spec: K-11 manual decisions stage individual spans; C6's bulk guarantee is narrower."""
    view, old, _ = await _sources(content_module)
    first = await _facts(content_module, old, "subentry.2", "Unchanged.", 17)
    facts = first.model_copy(update={"annotations": (first.annotations[0], first.annotations[0])})
    await _accept(knowledge, facts)
    content_module.impact.add_source(KnowledgeImpact(knowledge, content_module))
    await content_module.corpus_change_sets.merge(
        view.record.change_set_id, reviewed_head=view.head, actor=ACTOR, reason="Inspected."
    )
    for span in (0, 1):
        await content_module.impact.decide(
            view.record.change_set_id,
            [ImpactDecisionRequest(f"{facts.key}~{span}", ImpactDecisionKind.CARRY_FORWARD)],
            ACTOR,
        )
        proposed = await knowledge.extractions.list_of_project(
            PROJECT, state=CurationState.PROPOSED
        )
        assert len(proposed) == span


async def test_concurrent_bulk_calls_converge_on_one_real_result_revision(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """Spec: C6 concurrent requests may conflict, but cannot duplicate a carried revision."""
    view, old, _ = await _sources(content_module)
    facts = await _facts(content_module, old, "subentry.2", "Unchanged.", 17)
    await _accept(knowledge, facts)
    content_module.impact.add_source(KnowledgeImpact(knowledge, content_module))
    await content_module.corpus_change_sets.merge(
        view.record.change_set_id, reviewed_head=view.head, actor=ACTOR, reason="Inspected."
    )
    outcomes = await asyncio.gather(
        content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR),
        content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR),
        return_exceptions=True,
    )
    assert any(isinstance(outcome, tuple) for outcome in outcomes)
    for outcome in outcomes:
        if isinstance(outcome, BaseException):
            assert isinstance(outcome, DmwError)
            assert outcome.code is ErrorCode.CONTENT_VERSION_CONFLICT
    revisions = await knowledge.extractions.list_of_project(PROJECT, state=CurationState.PROPOSED)
    assert [str(revision.facts.key) for revision in revisions] == [
        str(ResultKey(facts.source.thread_id, 17, 1))
    ]


async def test_a_bulk_carry_builds_the_impact_report_once(
    content_module: ContentModule,
    knowledge: KnowledgeData,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Spec C6: owners apply decisions against the report they were selected from.
    view, old, _ = await _sources(content_module)
    facts = await _facts(content_module, old, "subentry.2", "Unchanged.", 17)
    await _accept(knowledge, facts)
    content_module.impact.add_source(KnowledgeImpact(knowledge, content_module))
    await content_module.corpus_change_sets.merge(
        view.record.change_set_id, reviewed_head=view.head, actor=ACTOR, reason="Inspected."
    )
    original = ImpactReportService.report
    reports = 0

    async def counted(
        service: ImpactReportService,
        change_set_id: ChangeSetId,
        *,
        reviewed_head: GitObjectId | None = None,
    ) -> ImpactReport:
        nonlocal reports
        reports += 1
        return await original(service, change_set_id, reviewed_head=reviewed_head)

    monkeypatch.setattr(ImpactReportService, "report", counted)
    (decision,) = await content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
    assert decision.decision is ImpactDecisionKind.CARRY_FORWARD
    assert reports == 1
