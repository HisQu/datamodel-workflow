"""Offline whole-document builder through the active accepted-example selector."""

from __future__ import annotations

from datamodel_workflow.generation.examples import ExampleSelectionRequest

from datamodel_workflow.core.errors import IntegrityViolation

import json

import pytest

from datamodel_workflow.generation.example_index import (
    build_example_index,
    index_document,
)
from datamodel_workflow.generation.examples import (
    document_vector_id,
    load_document_index,
    select_examples,
)
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from tests.support.examples import SNAPSHOT, AcceptedExamplesStore, annotation_record


def source(
    identifier, text, project="letters", corpus="correspondence", revision="edited-1"
):
    document = document_reference(
        project_id=project,
        corpus_id=corpus,
        document_id=identifier,
        revision=revision,
        text=text,
    )
    return SourceDocument(
        source_id="source",
        document=document,
        text=text,
        segments=(
            segment_reference(
                document=document, segment_id="body", text=text, start=0, end=len(text)
            ),
        ),
    )


class Encoder:
    def __init__(self):
        self.calls = []

    def encode(self, texts):
        self.calls.append(tuple(texts))
        return [(1.0, 0.0) if "petition" in text else (0.0, 1.0) for text in texts]


@pytest.mark.asyncio
async def test_produced_index_drives_exact_accepted_selection_with_neutral_ids(
    tmp_path,
):
    query = source("letter/query:\u03b1", "😀 petitioner petition")
    candidate = source("letter/example:β", "Another petition")
    wrong_scope = source("letter/example:β", candidate.text, project="other-project")
    stale = source(
        candidate.document.document_id, "Older petition", revision="edited-0"
    )
    path = tmp_path / "index.json"
    encoder = Encoder()
    sources = (query, candidate, wrong_scope, stale)
    revision = build_example_index(
        path,
        sources,
        embedder=encoder,
        model_id="offline-test",
        model_version="fixture-v1",
        dimension=2,
        batch_size=2,
    )
    ranker = load_document_index(path, revision)
    mapped = index_document(query).reference()
    assert mapped.embedded_segment.end == len(query.text)
    assert mapped.source_segments[0].text_sha256 == query.document.text_sha256
    assert len({document_vector_id(item.document) for item in sources}) == 4
    assert encoder.calls == [
        (query.text, candidate.text),
        (wrong_scope.text, stale.text),
    ]
    accepted = AcceptedExamplesStore(
        [candidate.document, stale.document, wrong_scope.document],
        {
            candidate.document.document_id: annotation_record(
                "Person", text=candidate.text
            ),
        },
    )

    async def current(references):
        return {candidate.document: candidate.text}

    result = await select_examples(
        accepted=accepted,
        ranker=ranker,
        current_loader=current,
        request=ExampleSelectionRequest(
            query=query.document,
            query_text=query.text,
            branch="research",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
            max_examples=1,
        ),
    )
    assert result.reason is None
    assert [example.document for example in result.examples] == [candidate.document]
    assert len(accepted.batch_calls) == 1


def test_build_command_uses_same_exact_jsonl_adapter(tmp_path, monkeypatch, capsys):
    from scripts import build_example_index as command

    sources = [
        source("record/a", "First petition"),
        source("record/b", "Second petition"),
    ]
    inputs = tmp_path / "sources.jsonl"
    inputs.write_text(
        "\n".join(item.model_dump_json() for item in sources), encoding="utf-8"
    )
    path = tmp_path / "index.json"
    monkeypatch.setattr(
        command, "LocalSentenceTransformer", lambda *args, **kwargs: Encoder()
    )
    assert (
        command.main(
            [
                "--sources",
                str(inputs),
                "--output",
                str(path),
                "--model-path",
                str(tmp_path),
                "--model-id",
                "offline-test",
                "--model-version",
                "fixture-v1",
                "--dimension",
                "2",
            ]
        )
        == 0
    )
    receipt = json.loads(capsys.readouterr().out)
    index = load_document_index(path, receipt["index_revision"])
    assert receipt["granularity"] == "whole-document"
    assert index.similar(
        document_vector_id(sources[0].document),
        sources[0].document.text_sha256,
        {document_vector_id(sources[1].document): sources[1].document.text_sha256},
        1,
    ).hits


def test_invalid_command_inputs_fail_before_model_loading(tmp_path, monkeypatch):
    from scripts import build_example_index as command

    model_calls = []

    def encoder(*args, **kwargs):
        model_calls.append((args, kwargs))
        return Encoder()

    monkeypatch.setattr(command, "LocalSentenceTransformer", encoder)
    valid_source = source("record/a", "First petition")
    path = tmp_path / "index.json"
    build_example_index(
        path,
        (valid_source,),
        embedder=Encoder(),
        model_id="offline-test",
        model_version="fixture-v1",
        dimension=2,
    )
    original = path.read_bytes()
    inputs = tmp_path / "invalid.jsonl"
    inputs.write_text('\n{"text":"PRIVATE_SOURCE_TEXT"}\n', encoding="utf-8")
    arguments = [
        "--sources",
        str(inputs),
        "--output",
        str(path),
        "--model-path",
        str(tmp_path),
        "--model-id",
        "offline-test",
        "--model-version",
        "fixture-v1",
        "--dimension",
        "2",
    ]
    with pytest.raises(ValueError):
        command.main(arguments)
    assert model_calls == []
    assert path.read_bytes() == original
    inputs.write_text(valid_source.model_dump_json() + "\n", encoding="utf-8")
    assert command.read_sources(inputs) == (valid_source,)
    with pytest.raises(ValueError):
        command.main([*arguments[:-1], "0"])
    assert model_calls == []
    assert path.read_bytes() == original


def test_loader_rejects_document_key_for_a_different_scoped_source(tmp_path):
    from embedding.document_index import write_index
    from dataclasses import replace

    current = source("record/a", "source text")
    mapped = index_document(current).reference()
    forged = replace(
        mapped, document=replace(mapped.document, project_id="different-project")
    )
    key = document_vector_id(current.document)
    path = tmp_path / "forged.json"
    valid_revision = build_example_index(
        path,
        (current,),
        embedder=Encoder(),
        model_id="offline",
        model_version="fixture-v1",
        dimension=2,
    )
    valid_ranker = load_document_index(path, valid_revision)
    assert (
        valid_ranker.similar(
            key, current.document.text_sha256, {"absent": "0" * 64}, 1
        ).reason
        == "no_candidate_vectors"
    )
    revision = write_index(
        path,
        model_id="offline",
        model_version="fixture-v1",
        dimension=2,
        preprocessing_version="exact-whole-document-v1",
        vectors={"opaque-vector": (1.0, 0.0)},
        text_hashes={"opaque-vector": current.document.text_sha256},
        references={"opaque-vector": forged},
    )
    assert key == forged.document.document_key
    exported = path.read_bytes()
    with pytest.raises(IntegrityViolation) as failure:
        load_document_index(path, revision)
    assert failure.value.code == ("integrity_violation")
    assert path.read_bytes() == exported
