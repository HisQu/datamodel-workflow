"""Reading the annual-reports seed (`server/seed/annual-reports`, MVP 2 lane D) for the
seed tests.

The seed has two layers of item files, in the layout of MVP 1's seed: `items/`, the
starter project, and `prepared/`, what the demo makes live, loaded on top as a fallback.
`fixtures/` holds invented annual-report chapters of "Fabelwerk AG" in the converter's
output shape. Everything in it is fictional.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pygit2
import pyoxigraph

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.kernel.refs import VersionRef
from tests.seed.seed_files import (
    DIRECTORY_KINDS,
    RDFS,
    SKOS,
    SeedItem,
    declared_item_id,
    item_file_codec,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.definition_files import ProcessContent

SEED_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "seed" / "annual-reports"
STARTER_DIRECTORY: Final = SEED_DIRECTORY / "items"
PREPARED_DIRECTORY: Final = SEED_DIRECTORY / "prepared"
FIXTURES_DIRECTORY: Final = SEED_DIRECTORY / "fixtures"
MVP_1_ITEMS_DIRECTORY: Final = SEED_DIRECTORY.parent / "processes" / "items"

INTANGIBLES: Final = "http://example.invalid/intangibles#"
TRIGGER_PHRASE: Final = f"{INTANGIBLES}triggerPhrase"
SCOPE_NOTE: Final = f"{SKOS}scopeNote"
SOURCES: Final = "http://example.invalid/sources/"
"""The base of the fictional evidence IRIs: `<base><document key>#<segment path>`."""
ONTOLOGY_MODULE_FILE: Final = "ontology-modules/intangibles-core.ttl"
SHAPES_FILE: Final = "shapes/intangibles-shapes.ttl"
TERM_CARD_MODULE: Final = f"01a15428-d26c-7087-b122-6c9d6957c49d@{'2' * 40}"
"""The module version the test's term cards name."""

LABEL_LIST_ITEM_ID: Final = "01a15428-d258-7f1f-82d9-fe68c25c7312"
CHECKLIST_ITEM_ID: Final = "01a15428-d257-739f-944b-bcee91b8b672"
GLOSSARY_ITEM_ID: Final = "01a15428-d278-795b-8020-c1140e7302ca"
REPLACED_BY_PREPARED: Final = frozenset({LABEL_LIST_ITEM_ID, CHECKLIST_ITEM_ID})
"""Starter placeholders that the prepared layer gives their demo content, as new
versions: the steps that read them name these item IDs."""
REPORT_IDS: Final = ("fabelwerk-2024-de", "fabelwerk-2025-de")


@cache
def layer_items(layer: Path) -> tuple[SeedItem, ...]:
    """Every item of one layer, parsed by the server's codec at the version its bytes are."""
    codec = item_file_codec()
    items: list[SeedItem] = []
    for directory, kind in DIRECTORY_KINDS.items():
        for path in sorted((layer / directory).glob("*")):
            content = path.read_bytes()
            reference = VersionRef.parse(f"{declared_item_id(content)}@{pygit2.hash(content)}")
            items.append(SeedItem(path, kind, codec.item_version(reference, content)))
    return tuple(items)


def loaded_items(*layers: Path) -> tuple[SeedItem, ...]:
    """The items current after loading `layers` in order: a later layer's item replaces an
    earlier one with the same item ID."""
    current: dict[str, SeedItem] = {}
    for layer in layers:
        current |= {str(item.version.reference.item_id): item for item in layer_items(layer)}
    return tuple(current.values())


def definitions_of(items: tuple[SeedItem, ...]) -> dict[VersionRef, ProcessContent]:
    return {
        item.version.reference: item.version.content
        for item in items
        if isinstance(item.version, ProcessItemVersion)
    }


def layer_file(layer: Path, relative: str) -> bytes:
    return (layer / relative).read_bytes()


def json_object(value: JsonValue) -> dict[str, JsonValue]:
    assert isinstance(value, dict)
    return value


def json_list(value: JsonValue) -> list[JsonValue]:
    assert isinstance(value, list)
    return value


@dataclass(frozen=True, slots=True)
class FixtureDocument:
    """One record of the converter's output: the import record and its pre-split tree."""

    key: str
    text: str
    metadata: dict[str, str]
    segments: dict[str, JsonValue]

    def import_record(self) -> dict[str, JsonValue]:
        """The record as "Ingest a report" imports it: its text, metadata and pre-split segments."""
        metadata: dict[str, JsonValue] = dict(self.metadata)
        return {"key": self.key, "text": self.text, "metadata": metadata, "segments": self.segments}


@cache
def fixture_documents() -> tuple[FixtureDocument, ...]:
    documents: list[FixtureDocument] = []
    for report_id in REPORT_IDS:
        records = _json_lines(FIXTURES_DIRECTORY / "documents" / f"{report_id}.jsonl")
        trees = {
            str(tree["key"]): json_object(tree["segments"])
            for tree in _json_lines(FIXTURES_DIRECTORY / "segments" / f"{report_id}.jsonl")
        }
        documents.extend(
            FixtureDocument(
                key=str(record["key"]),
                text=str(record["text"]),
                metadata={
                    str(name): str(value) for name, value in json_object(record["metadata"]).items()
                },
                segments=trees[str(record["key"])],
            )
            for record in records
        )
    return tuple(documents)


def fixture_document(key: str) -> FixtureDocument:
    (document,) = [document for document in fixture_documents() if document.key == key]
    return document


def _json_lines(path: Path) -> list[dict[str, JsonValue]]:
    return [json_object(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines()]


def segment_at(document: FixtureDocument, path: str) -> dict[str, JsonValue]:
    """The segment at a path such as `subsection.2/table.1/row.3`."""
    segment = document.segments
    for step in path.split("/"):
        segment_type, _, ordinal = step.partition(".")
        (segment,) = [
            json_object(child)
            for child in json_list(segment["children"])
            if json_object(child)["type"] == segment_type
            and json_object(child)["ordinal"] == (int(ordinal) if ordinal else None)
        ]
    return segment


def text_of(document: FixtureDocument, segment: dict[str, JsonValue]) -> str:
    start, end = segment["start"], segment["end"]
    assert isinstance(start, int)
    assert isinstance(end, int)
    return document.text[start:end]


def leaf_units(document: FixtureDocument, segment_type: str) -> list[JsonValue]:
    """Every segment of one type as a `text_unit`, as `subject_text` with a segment-type
    scope renders it; the unit names the document key instead of its version."""
    units: list[JsonValue] = []

    def visit(segment: dict[str, JsonValue], path: tuple[str, ...]) -> None:
        for child in json_list(segment["children"]):
            node = json_object(child)
            ordinal = node["ordinal"]
            step = str(node["type"]) if ordinal is None else f"{node['type']}.{ordinal}"
            if node["type"] == segment_type:
                units.append(
                    {
                        "unit": f"{document.key}#{'/'.join((*path, step))}",
                        "text": text_of(document, node),
                        "text_sha256": "sha256:" + "0" * 64,
                        "source_map": [],
                    }
                )
            visit(node, (*path, step))

    visit(document.segments, ())
    return units


@cache
def term_cards() -> tuple[dict[str, JsonValue], ...]:
    """Class cards of the prepared module with its trigger phrases and scope notes, shaped
    like the `term_cards` value of `ontology_terms@2`."""
    store = pyoxigraph.Store()
    store.load(
        layer_file(PREPARED_DIRECTORY, ONTOLOGY_MODULE_FILE), format=pyoxigraph.RdfFormat.TURTLE
    )

    def literals(subject: pyoxigraph.NamedNode, predicate: str) -> list[JsonValue]:
        return [
            {"text": quad.object.value, "language": quad.object.language}
            for quad in store.quads_for_pattern(subject, pyoxigraph.NamedNode(predicate), None)
            if isinstance(quad.object, pyoxigraph.Literal)
        ]

    owl_class = pyoxigraph.NamedNode("http://www.w3.org/2002/07/owl#Class")
    rdf_type = pyoxigraph.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
    sub_class_of = pyoxigraph.NamedNode(f"{RDFS}subClassOf")
    cards: list[dict[str, JsonValue]] = []
    for quad in store.quads_for_pattern(None, rdf_type, owl_class):
        subject = quad.subject
        assert isinstance(subject, pyoxigraph.NamedNode)
        definitions_found = literals(subject, f"{SKOS}definition")
        cards.append(
            {
                "iri": subject.value,
                "kind": "class",
                "labels": literals(subject, f"{RDFS}label"),
                "definition": definitions_found[0] if definitions_found else None,
                "parents": [
                    parent.object.value
                    for parent in store.quads_for_pattern(subject, sub_class_of, None)
                    if isinstance(parent.object, pyoxigraph.NamedNode)
                ],
                "domain": [],
                "range": [],
                "module": TERM_CARD_MODULE,
                "annotations": {
                    property_iri: literals(subject, property_iri)
                    for property_iri in (TRIGGER_PHRASE, f"{SKOS}example", SCOPE_NOTE)
                },
            }
        )
    return tuple(sorted(cards, key=lambda card: str(card["iri"])))
