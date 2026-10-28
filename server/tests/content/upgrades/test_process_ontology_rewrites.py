"""The rewrite of one item to the DMW process ontology 1.0.0, by how it uses each term
(V15, V21, AR-05): meaning-preserving uses are rewritten, the rest are named for curators;
and every seed DMW ships is already in 1.0.0's terms. Fictional items only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import read_item_file
from dmw.content.upgrades.process_ontology_1.currentness import needs_next_version
from dmw.content.upgrades.process_ontology_1.rewrites import TermUse, rewrite_item
from dmw.content.upgrades.undeclared_process_terms import undeclared_process_terms
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from tests.content.upgrades.release_2 import (
    INPUT_VARIABLES_OF_DEFINITIONS,
    PROCESS,
    QUESTION_FILE,
    RELEASE_2_SHAPES,
    STEP_FILE,
    file_bytes,
)
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from dmw.content.project.item_files import ItemFileCodec

SEEDS: Final = Path(__file__).resolve().parents[3] / "seed"
SHIPPED_SEEDS: Final = ("library", "rg", "rg-library", "text-corpus", "processes", "annual-reports")
_SHAPES_ID: Final = ItemId.parse("019a1111-0000-7000-8000-0000000000a1")


@pytest.fixture(scope="module")
def codec() -> ItemFileCodec:
    return item_file_codec()


def _shapes_file(codec: ItemFileCodec, turtle: str) -> bytes:
    """A process shapes item as the server stores it."""
    written = (
        f"# dmw-shapes/1\n# item_id: {_SHAPES_ID}\n# name: Fictional shapes\n"
        f"# inference: owl_2_rl\n# graph: process\n\n{turtle}"
    )
    return codec.serialise(_SHAPES_ID, read_item_file(written.encode()).content)


def _next(codec: ItemFileCodec, file: bytes) -> bytes:
    rewrite = rewrite_item(file, codec)
    assert rewrite.judgements == ()
    assert rewrite.content is not None
    return codec.serialise(read_item_file(file).item_id, rewrite.content)


def test_prose_and_type_references_take_their_replacements(codec: ItemFileCodec) -> None:
    step = file_bytes(STEP_FILE)
    assert undeclared_process_terms(step, codec) == {"Port", "Step"}
    rewritten = _next(codec, step)
    assert undeclared_process_terms(rewritten, codec) == frozenset()
    assert "dmwp:Parameter" in json.loads(rewritten)["instructions"]
    assert "dmwp:StepDefinition" in json.loads(rewritten)["instructions"]


def test_a_shape_is_rewritten_term_by_term(codec: ItemFileCodec) -> None:
    rewritten = _next(codec, _shapes_file(codec, RELEASE_2_SHAPES)).decode()
    assert undeclared_process_terms(rewritten.encode(), codec) == frozenset()
    assert "dmwp:WorkflowStep" in rewritten
    assert "dmwp:usesDefinition" in rewritten


def test_a_question_keeps_its_prefixes_and_drops_its_leftover_inference(
    codec: ItemFileCodec,
) -> None:
    question = file_bytes(QUESTION_FILE)
    assert needs_next_version(question, codec)
    rewritten = json.loads(_next(codec, question))
    assert "?step a dmwp:StepDefinition ; dmwp:hasCurator ?curator" in rewritten["sparql"]
    assert rewritten["inference"] == "owl_2_rl"
    assert not needs_next_version(file_bytes(rewritten), codec)


def test_input_variables_of_definitions_need_judgement(codec: ItemFileCodec) -> None:
    """VR-4: in 1.0.0 only Workflow steps have `p-plan:hasInputVar`."""
    rewrite = rewrite_item(_shapes_file(codec, INPUT_VARIABLES_OF_DEFINITIONS), codec)
    assert rewrite.content is None
    assert [judgement.term for judgement in rewrite.judgements] == [
        "http://purl.org/net/p-plan#hasInputVar"
    ]


@pytest.mark.parametrize(
    ("query", "use"),
    [
        # V22: `valueType` sits one `typeAlternative` hop away from where `dataType` sat.
        ("SELECT ?type WHERE { ?port dmwp:dataType ?type }", TermUse.QUERY),
        # A value class in a query would read an entity class as a datatype.
        ("SELECT ?value WHERE { ?value a dmwp:Text }", TermUse.QUERY),
        # 1.0.0 dropped the unbuilt terms (V22).
        ("SELECT ?book WHERE { ?book a dmwp:Cookbook }", TermUse.QUERY),
    ],
)
def test_a_query_whose_meaning_would_change_needs_judgement(
    codec: ItemFileCodec, query: str, use: TermUse
) -> None:
    question = {**QUESTION_FILE, "sparql": f"PREFIX dmwp: <{PROCESS}>\n{query}\n"}
    rewrite = rewrite_item(file_bytes(question), codec)
    assert rewrite.content is None
    assert {judgement.use for judgement in rewrite.judgements} == {use}


DOMAIN: Final = "https://example.invalid/domain#"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        # A prefix the query binds elsewhere names no process term.
        (
            f"PREFIX dmwp: <{DOMAIN}>\nASK {{ ?s a dmwp:Step }}\n",
            f"PREFIX dmwp: <{DOMAIN}>\nASK {{ ?s a dmwp:Step }}\n",
        ),
        # Strings and comments are data: only the term is rewritten.
        (
            f'PREFIX dmwp: <{PROCESS}>\n# dmwp:Step\nASK {{ ?s a dmwp:Step ; ?p "dmwp:Step" }}',
            f"PREFIX dmwp: <{PROCESS}>\n# dmwp:Step\n"
            'ASK { ?s a dmwp:StepDefinition ; ?p "dmwp:Step" }',
        ),
        # Any prefix the query binds to the process namespace, and a full IRI.
        (
            f"PREFIX p: <{PROCESS}>\nASK {{ ?s a p:Step ; <{PROCESS}curatedBy> ?c }}\n",
            f"PREFIX p: <{PROCESS}>\nASK {{ ?s a p:StepDefinition ; <{PROCESS}hasCurator> ?c }}\n",
        ),
    ],
    ids=["rebound-prefix", "strings-and-comments", "other-prefix-and-full-iri"],
)
def test_a_query_rewrite_changes_only_its_process_terms(
    codec: ItemFileCodec, query: str, expected: str
) -> None:
    question = file_bytes({**QUESTION_FILE, "sparql": query, "inference": "owl_2_rl"})
    rewrite = rewrite_item(question, codec)
    assert rewrite.judgements == ()
    rewritten = query if rewrite.content is None else json.loads(_next(codec, question))["sparql"]
    assert rewritten == expected
    assert needs_next_version(question, codec) is (query != expected)


def test_a_query_naming_dmwp_without_declaring_it_needs_judgement(codec: ItemFileCodec) -> None:
    """What an undeclared prefix names depends on where the query runs, so no scan settles
    it: its curators do."""
    question = {**QUESTION_FILE, "sparql": "ASK { ?s a dmwp:Step }\n"}
    rewrite = rewrite_item(file_bytes(question), codec)
    assert rewrite.content is None
    assert [(judgement.use, judgement.term) for judgement in rewrite.judgements] == [
        (TermUse.QUERY, f"{PROCESS}Step")
    ]


def test_a_class_extending_a_value_class_needs_judgement(codec: ItemFileCodec) -> None:
    """AR-05: a project class under `dmwp:Text` is an entity class, not a datatype."""
    module_id = ItemId.parse("019a1111-0000-7000-8000-0000000000a2")
    module = (
        f"# dmw-ontology-module/1\n# item_id: {module_id}\n# name: Fictional letters\n\n"
        f"@prefix dmwp: <{PROCESS}> .\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        "<https://example.invalid/letters#Salutation> rdfs:subClassOf dmwp:Text .\n"
    ).encode()
    rewrite = rewrite_item(codec.serialise(module_id, read_item_file(module).content), codec)
    assert rewrite.content is None
    assert {judgement.use for judgement in rewrite.judgements} == {TermUse.CLASS_EXTENSION}


@pytest.mark.parametrize("seed", SHIPPED_SEEDS)
def test_every_shipped_seed_is_in_the_ontologys_terms(codec: ItemFileCodec, seed: str) -> None:
    """V15: what DMW ships needs no next version; only `history/` keeps release 2."""
    items = [
        path
        for layer in ("items", "prepared", "rg-derived/items")
        for path in sorted((SEEDS / seed / layer).rglob("*"))
        if path.is_file() and _is_item_file(path)
    ]
    assert items
    stale = [
        str(path.relative_to(SEEDS))
        for path in items
        if needs_next_version(path.read_bytes(), codec)
    ]
    assert stale == []


def _is_item_file(path: Path) -> bool:
    try:
        read_item_file(path.read_bytes())
    except DmwError:
        return False
    return True
