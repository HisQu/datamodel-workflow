"""The embedding adapter's corpus tools (workflow design 0.4 and 0.8): `encode_corpus` encodes
one vector per subentry with its header (R2), `rank_examples` ranks by stored vectors only, with
v1's two policies (R3), and says what to run when the corpus version has no index. Their pure
cores run here without the embedding package; the connector's sandbox runs `rank_examples` on
its fixture. Fictional vectors only."""

from __future__ import annotations

import base64
import importlib.util
import math
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from tests.seed.seed_files import run_seed_tool

if TYPE_CHECKING:
    from types import ModuleType

TOOLS: Final = Path(__file__).resolve().parents[2] / "seed" / "library" / "items" / "tools"
ENTRY: Final = "0192f0e2-0000-7000-8000-000000000001@1111111111111111111111111111111111111111"
NEAR: Final = "0192f0e2-0000-7000-8000-000000000002@2222222222222222222222222222222222222222"
FAR: Final = "0192f0e2-0000-7000-8000-000000000003@3333333333333333333333333333333333333333"


def _tool(file: str) -> ModuleType:
    """A library tool's module, loaded without writing bytecode beside it: a `__pycache__`
    folder in the seed's tools would be read as an item."""
    name = "tool_" + file.replace("-", "_").removesuffix(".py")
    specification = importlib.util.spec_from_file_location(name, TOOLS / file)
    assert specification is not None
    assert specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    sys.modules[name] = module
    writes, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        specification.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = writes
    return module


EMBED: Final = _tool("encode-corpus.py")
RANK: Final = _tool("rank-examples.py")


def _unit(document: str, path: str, text: str) -> dict[str, object]:
    return {"unit": f"{document}#{path}", "text": text, "raw_length": len(text) - 1}


def _record(vectors: list[list[float]], lengths: list[int]) -> str:
    data = EMBED.record_bytes([EMBED.normalised(vector) for vector in vectors], lengths, 2)
    return base64.b64encode(data).decode("ascii")


def _scope(
    candidates: dict[str, str], *, status: str = "complete", subject: str | None = ENTRY
) -> dict[str, object]:
    return {
        "kind": "derived_records",
        "record_kind": "corpus-vectors/1",
        "status": status,
        "identity_digest": "sha256-jcs:" + "a" * 64 if status == "complete" else None,
        "identity": {"encoder": "fictional"} if status == "complete" else None,
        "published_by": None,
        "subject": subject,
        "candidates": [
            {"item": item, "document": document} for item, document in candidates.items()
        ],
        "left_out": [],
    }


def test_each_subentry_is_encoded_with_its_header_and_a_header_alone_once() -> None:
    """Spec: 0.8 R2: each subentry vector includes its vita header, as v1 encoded it
    (lemma_embedding.py:177-182), in reading order; an entry without subentries is one vector
    of its header. Raw lengths are header + space + subentry, as selection_logic weighs them."""
    units = [
        _unit(ENTRY, "subentry.10", "tenth"),
        _unit(ENTRY, "head", "Anna Erfunden"),
        _unit(ENTRY, "subentry.2", "second"),
        _unit(ENTRY, "subentry.1", "first"),
        _unit(NEAR, "head", "Imma Beispiel"),
    ]

    documents = EMBED.documents_of(units, "head", "subentry")

    assert [text for text, _ in documents[ENTRY]] == [
        "Anna Erfunden first",
        "Anna Erfunden second",
        "Anna Erfunden tenth",
    ]
    assert [length for _, length in documents[ENTRY]] == [12 + 1 + 4, 12 + 1 + 5, 12 + 1 + 4]
    assert documents[NEAR] == [("Imma Beispiel", 12)]


def test_a_record_holds_one_normalised_vector_per_unit_and_their_lengths() -> None:
    """Spec: corpus-vectors/1 as both tools' headers state it: what embed_units writes,
    rank_examples reads back unit by unit."""
    data = base64.b64decode(_record([[3.0, 4.0], [0.0, 2.0]], [17, 9]))

    vectors, lengths = RANK.vectors_of(data)

    assert lengths == [17, 9]
    assert [[round(value, 6) for value in vector] for vector in vectors] == [[0.6, 0.8], [0.0, 1.0]]
    with pytest.raises(ValueError, match="does not hold"):
        RANK.vectors_of(data[:-1])


def test_the_expansion_hands_encode_corpus_its_units_by_digest_alone(tmp_path: Path) -> None:
    """Spec (0.4): with `inline` off, `expand_abbreviations` puts no units in the Thread; its
    `expanded_file` names by digest the PC's derived data, from which `encode_corpus` reads
    each unit expanded, with its raw length. The tool runs on the connector's own SDK, whose
    `derivedData(digest)` and the Python SDK's `derived_data` name the same folder."""
    table: dict[str, object] = {
        "ref": FAR,
        "kind": "artifact",
        "content": {
            "kind": "artifact",
            "name": "Fictional abbreviations",
            "description": "",
            "derived_from": [],
            "media_type": "application/json",
            "schema": "dmw-abbreviation-table/1",
            "content": {
                "entries": [{"abbreviation": "cler.", "expansion": "clericus"}],
                "case_sensitive": True,
            },
        },
    }
    raw = "Ortwin Fabelmann cler."
    units = [{"unit": ENTRY, "text": raw, "text_sha256": "sha256:" + "0" * 64, "source_map": []}]
    request = {"inputs": {"table": table, "units": units}, "parameters": {"inline": False}}

    written = run_seed_tool("expand-abbreviations.mjs", request, tmp_path, TOOLS.parent)

    assert written["expanded"] == []
    reference = written["expanded_file"]
    assert isinstance(reference, dict)
    digest = str(reference["digest"]).removeprefix("sha256:")
    read = list(EMBED.expanded_units(reference, tmp_path / "derived" / "entries" / digest))
    assert [(unit["unit"], unit["text"], unit["raw_length"]) for unit in read] == [
        (ENTRY, "Ortwin Fabelmann clericus", len(raw))
    ]


def test_a_corpus_version_without_a_complete_index_returns_nothing_and_names_embed_the_corpus() -> (
    None
):
    """Spec: the brief: no expansion and no encoding in a Run; with no complete index, return
    nothing, say why and name "Embed the corpus"."""
    examples, note = RANK.ranked(_scope({}, status="none"), {}, 5, "mean_pooling")

    assert examples == []
    assert note == 'This corpus version has no complete index yet: run "Embed the corpus".'
    unindexed, why = RANK.ranked(_scope({}, subject=None), {}, 5, "mean_pooling")
    assert unindexed == []
    assert why == "The entry is not a document of this corpus version."


def test_mean_pooling_ranks_by_the_inner_product_of_mean_vectors() -> None:
    """Spec: 0.8 R3, annotation: v1 NER's mean pooling (example_retrieval.py:46-86): the
    candidate whose mean vector lies closest to the entry's comes first; fewer candidates
    than asked give fewer examples and say so."""
    texts = {
        ENTRY: _record([[1.0, 0.0], [1.0, 0.2]], [10, 10]),
        NEAR: _record([[1.0, 0.1]], [10]),
        FAR: _record([[0.0, 1.0]], [10]),
    }
    scope = _scope({"example-far": FAR, "example-near": NEAR})

    examples, note = RANK.ranked(scope, texts, 5, "mean_pooling")

    assert [example["ref"] for example in examples] == ["example-near", "example-far"]
    assert examples[0]["score"] > examples[1]["score"]
    assert note == "Only 2 candidates were eligible."


def test_subentry_selection_lets_each_subentry_bring_its_own_best_candidate() -> None:
    """Spec: 0.8 R3, modelling and extraction: v1 OPA's selection_logic. The entry's longest
    subentry brings its best hit first, then each shorter one brings its own; mean pooling
    would rank by the averaged entry instead and put a candidate close to neither first."""
    middle = "0192f0e2-0000-7000-8000-000000000004@4444444444444444444444444444444444444444"
    texts = {
        ENTRY: _record([[1.0, 0.0], [0.0, 1.0]], [40, 10]),
        NEAR: _record([[1.0, 0.05]], [10]),  # the long subentry's twin
        FAR: _record([[0.05, 1.0]], [10]),  # the short subentry's twin
        middle: _record([[1.0, 1.0]], [10]),  # close to the average, to neither subentry
    }
    scope = _scope({"long-twin": NEAR, "short-twin": FAR, "average": middle})

    selected, _ = RANK.ranked(scope, texts, 2, "subentry_selection")
    pooled, _ = RANK.ranked(scope, texts, 2, "mean_pooling")

    assert [example["ref"] for example in selected] == ["long-twin", "short-twin"]
    assert pooled[0]["ref"] == "average"
    assert all(math.isfinite(example["score"]) for example in selected)
