"""Segment subjects pin their text and paths; annotations retain document offsets."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.public.process import SubjectTextSelector
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentRef
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.preparation.rendering import subject_text
from dmw.threads.preparation.selector_reads import SelectorReader
from dmw.threads.preparation.selector_values import SelectorValueReader
from dmw.threads.services.output_checks.annotations import AnnotationDraft
from dmw.threads.services.output_checks.annotations import anchor_annotations as _anchor
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_segment_subject_renders_only_its_pinned_text_and_records_provenance(
    world: World,
) -> None:
    reference = f"{world.document}#subentry.1"
    bindings = world.bindings.model_copy(update={"subject": reference})
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate one petition",
        workflow=world.workflow,
        bindings=bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="segment",
    )
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        loaded = await world.threads.runner.load(loaded.thread.thread_id)
        request = next(
            e.payload for e in loaded.path if isinstance(e.payload, TurnRequestedPayload)
        )
        prompt = next(block.text for block in request.input if block.purpose == "step_prompt")
        assert "[subentry.1] 1. Asks for a benefice in Sonstwo; granted." in prompt
        assert "dispensation" not in prompt
        assert "[head]" not in prompt
        assert request.versions_used.subject == reference
        assert any(reference in p.references_read for p in request.versions_used.placeholders)

    # Updating the corpus cannot move an existing subject or change its rendered input.
    corpus_version = CollectionVersionRef.parse(bindings.corpus_version or "")
    await world.content.corpora.import_documents(
        corpus_id=corpus_version.collection_id,
        request=CorpusImportRequest(
            records=(CorpusImportRecord(key="1/1", text="A replacement.\n1. Changed entirely."),),
            mode=ImportMode.UPSERT,
            segmentation=None,
        ),
        expected_version=corpus_version.commit,
        actor=world.host,
    )
    subject = await SelectorReader(world.content).subject(bindings)
    await world.threads.starts.check_bindings(world.project_id, bindings, reader=world.host)
    assert subject is not None
    assert subject.text == "1. Asks for a benefice in Sonstwo; granted."
    assert (
        await world.content.corpora.open_segment(SegmentRef.parse(reference))
    ).text == subject.text
    for rendering in ("plain", "numbered_segments"):
        selector = SubjectTextSelector.model_validate(
            {
                "kind": "subject_text",
                "version": 1,
                "scope": {"segment_type": "subentry"},
                "render": rendering,
            }
        )
        rendered = subject_text(subject.document, subject.segment, subject.path, selector)
        assert rendered == f"[subentry.1] {subject.text}"
        value = await SelectorValueReader(world.content).render(
            selector, bindings, subject, project_id=world.project_id
        )
        assert isinstance(value.value, list)
        assert len(value.value) == 1
        assert isinstance(value.value[0], dict)
        assert value.value[0]["unit"] == reference
        assert value.value[0]["text"] == subject.text


async def test_annotations_map_segment_quotes_to_absolute_document_offsets(world: World) -> None:
    version = await world.content.corpora.open_document(world.document)
    scope = SegmentRef.parse(f"{world.document}#subentry.1")
    drafts = [AnnotationDraft("subentry.1", "Sonstwo", 1, "place", "")]
    annotations, problems = _anchor(
        version.document, world.document, drafts, frozenset({"place"}), scope=scope
    )
    assert problems == []
    (annotation,) = annotations
    assert annotation.start == version.document.text.index("Sonstwo")
    assert version.document.text[annotation.start : annotation.end] == annotation.quote
    assert annotation.segment == str(scope)
    outside = [AnnotationDraft("subentry.2", "dispensation", 1, "place", "")]
    assert (
        _anchor(version.document, world.document, outside, frozenset({"place"}), scope=scope)[0]
        == []
    )
    assert "outside" in str(
        _anchor(version.document, world.document, outside, frozenset({"place"}), scope=scope)[1]
    )


async def test_nonexistent_subject_segment_is_rejected_before_start(world: World) -> None:
    bindings = world.bindings.model_copy(update={"subject": f"{world.document}#subentry.999"})
    with pytest.raises(DmwError) as error:
        await world.threads.starts.check_bindings(world.project_id, bindings, reader=world.host)
    assert error.value.code is ErrorCode.RESOURCE_NOT_FOUND
