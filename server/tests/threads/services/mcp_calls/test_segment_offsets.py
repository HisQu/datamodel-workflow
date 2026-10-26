"""Code-point spans of nested segment subjects, including repeated Unicode quotes."""

from dmw.content.public.corpus import CorpusDocument, Segment
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, SegmentRef, VersionRef
from dmw.threads.services.output_checks.annotations import AnnotationDraft
from dmw.threads.services.output_checks.annotations import anchor_annotations as _anchor


def test_nested_segment_offsets_use_the_original_document_code_points() -> None:
    text = "🎭 Préface\nScène\nÉloïse 😀 Éloïse\nOther scene"
    start = text.index("Éloïse")
    end = text.index("\nOther")
    speech = Segment("speech", 1, start, end, ())
    scene = Segment("scene", 2, text.index("Scène"), end, (speech,))
    root = Segment("play", None, 0, len(text), (scene,))
    item = ItemId.generate()
    reference = VersionRef(item_id=item, version=GitObjectId("a" * 40))
    document = CorpusDocument(item, "play", {}, text, root)
    annotations, problems = _anchor(
        document,
        reference,
        [AnnotationDraft("scene.2/speech.1", "Éloïse", 2, "person", "")],
        frozenset({"person"}),
        scope=SegmentRef.parse(f"{reference}#scene.2"),
    )
    assert problems == []
    (annotation,) = annotations
    assert annotation.start == text.rindex("Éloïse")
    assert text[annotation.start : annotation.end] == "Éloïse"
