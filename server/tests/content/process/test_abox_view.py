"""A project's view profile as data (abox-view.md AB-5): the `dmw-abox-view/1` artifact schema,
which names the evidence layer of the project's instance data. Pure; fictional terms only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.content.ontology.model_graph import ModelGraph
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.public.process import ABOX_VIEW_SCHEMA, AboxView, artifact_content_as
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax

if TYPE_CHECKING:
    from pydantic import JsonValue

SCHEMA: Final = "dmw-abox-view/1"
MENTION: Final = "http://example.invalid/fictional#Mention"
STATUS: Final = "http://example.invalid/fictional#status"


def _artifact(content: JsonValue) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "View profile",
            "media_type": "application/json",
            "schema": SCHEMA,
            "derived_from": [],
            "content": content,
        }
    )


ASSERTS: Final = "http://example.invalid/fictional#asserts"
TAKES_PART: Final = "http://example.invalid/fictional#takesPart"
ACTOR: Final = "http://example.invalid/fictional#actor"
ROLE: Final = "http://example.invalid/fictional#role"


VACANCY: Final = "http://example.invalid/fictional#Vacancy"
CHAPEL: Final = "http://example.invalid/fictional#Chapel"
INTERIM: Final = "built provisionally, removed once the data model has labelled role terms"


def _with_role_words(role_words: JsonValue) -> JsonValue:
    participation = {"property": TAKES_PART, "actor": ACTOR, "role": ROLE, "role_words": role_words}
    return {
        "evidence": {"classes": [MENTION]},
        "statements": {"content": [ASSERTS], "participation": participation},
    }


ONE_WORD: Final[dict[str, JsonValue]] = {
    "event": VACANCY,
    "role_class": CHAPEL,
    "words": [{"language": "en", "text": "of"}],
}


PERSON: Final = "http://example.invalid/fictional#Person"
PLACE: Final = "http://example.invalid/fictional#Place"
DERIVED: Final = "http://example.invalid/fictional#derivedFrom"
ATTESTS: Final = "http://example.invalid/fictional#attests"


YEAR: Final = "http://example.invalid/fictional#year"
AMOUNT: Final = "http://example.invalid/fictional#Amount"


@pytest.mark.parametrize(
    "written",
    [
        {"evidence": {"classes": [MENTION], "properties": [STATUS]}},
        {
            "evidence": {"classes": [MENTION]},
            "statements": {
                "content": [ASSERTS],
                "participation": {"property": TAKES_PART, "actor": ACTOR, "role": ROLE},
            },
        },
        # Spec: Johannes, 4 Nov 16:37-16:39 (orchestrator 17:00): until the data model labels its
        # role terms, an interim list in the project's profile words a role the data gives as an
        # individual, by the event's class and the role's class, and says in the profile that it
        # is interim. No words in the web.
        _with_role_words(
            {
                "interim": INTERIM,
                "words": [
                    {
                        "event": VACANCY,
                        "role_class": CHAPEL,
                        "words": [
                            {"language": "en", "text": "previous holder of"},
                            {"language": "de", "text": "früherer Inhaber von"},
                        ],
                    }
                ],
            }
        ),
        # Spec: Daniel's viewer (the bar, 4 Nov): cards of persons, places and the like after the
        # texts, in titled groups; conclusions with the statements they rest on.
        {
            "evidence": {"classes": [MENTION]},
            "entities": [
                {"classes": [PERSON], "title": [{"language": "en", "text": "Persons"}]},
                {"classes": [PLACE]},
            ],
            "entity_links": [ATTESTS],
            "conclusions": {"premises": DERIVED},
        },
        # Spec: Daniel's viewer, the bar (4 Nov): each text's date and archive reference in its
        # head, dates and amounts read as one value ("26 Aug 1455", "8 marks of silver").
        {
            "evidence": {"classes": [MENTION]},
            "texts": {"classes": [PLACE], "date": [DERIVED], "archive": [ATTESTS]},
            "dates": {"classes": [PLACE], "year": YEAR},
            "amounts": {"classes": [AMOUNT], "value": YEAR, "unit": ATTESTS},
        },
    ],
    ids=[
        "evidence classes and properties",
        "how a statement reads",
        "interim role words",
        "entity groups and conclusions",
        "text facts, dates and amounts",
    ],
)
def test_a_profile_that_names_its_evidence_classes_and_properties_is_kept_as_written(
    written: JsonValue,
) -> None:
    assert _artifact(written).content == written


@pytest.mark.parametrize(
    "content",
    [
        {},
        {"evidence": {}},
        {"evidence": {"classes": [], "properties": []}},
        {"evidence": {"classes": [MENTION, MENTION]}},
        {"evidence": {"classes": ["Mention"]}},
        {"evidence": {"classes": [MENTION]}, "sections": []},
        {"evidence": {"classes": [f"{MENTION}{n}" for n in range(51)]}},
        {"evidence": {"classes": [MENTION]}, "statements": {"content": []}},
        {"evidence": {"classes": [MENTION]}, "statements": {"content": [ASSERTS, ASSERTS]}},
        {
            "evidence": {"classes": [MENTION]},
            "statements": {"content": [ASSERTS], "participation": {"property": TAKES_PART}},
        },
        {"evidence": {"classes": [MENTION]}, "entities": [{"classes": []}]},
        {
            "evidence": {"classes": [MENTION]},
            "entities": [{"classes": [PERSON]}, {"classes": [PERSON]}],
        },
        {
            "evidence": {"classes": [MENTION]},
            "entities": [
                {
                    "classes": [PERSON],
                    "title": [{"language": "en", "text": "A"}, {"language": "en", "text": "B"}],
                }
            ],
        },
        {
            "evidence": {"classes": [MENTION]},
            "entities": [{"classes": [PERSON], "title": [{"language": "en", "text": ""}]}],
        },
        {"evidence": {"classes": [MENTION]}, "conclusions": {"premises": "derivedFrom"}},
        {"evidence": {"classes": [MENTION]}, "entity_links": [ATTESTS, ATTESTS]},
        {"evidence": {"classes": [MENTION]}, "entity_links": ["attests"]},
        # #256: a link that gives a record's words is one by which evidence reaches an entity.
        {"evidence": {"classes": [MENTION]}, "entity_links": [ATTESTS], "word_links": [MENTION]},
        {"evidence": {"classes": [MENTION]}, "families": [{"classes": [PLACE], "colour": "red"}]},
        {"evidence": {"classes": [MENTION]}, "name_notes": ["(proxy)"]},
        {"evidence": {"classes": [MENTION]}, "texts": {"classes": []}},
        {"evidence": {"classes": [MENTION]}, "dates": {"classes": [PLACE]}},
        {"evidence": {"classes": [MENTION]}, "amounts": {"classes": [AMOUNT], "value": YEAR}},
        # Spec: P1's approved class-only slice accepts only statement/part class IRIs.
        {"evidence": {"classes": [MENTION]}, "roles": {"section": [MENTION]}},
        {"evidence": {"classes": [MENTION]}, "roles": {"statement": ["not an IRI"]}},
        {"evidence": {"classes": [MENTION]}, "roles": {"part": []}},
        {"evidence": {"classes": [MENTION]}, "roles": {"label": "Claim"}},
        _with_role_words({"words": [ONE_WORD]}),
        _with_role_words({"interim": "", "words": [ONE_WORD]}),
        _with_role_words({"interim": INTERIM, "words": []}),
        _with_role_words({"interim": INTERIM, "words": [ONE_WORD, ONE_WORD]}),
        _with_role_words({"interim": INTERIM, "words": [{**ONE_WORD, "words": []}]}),
        _with_role_words(
            {
                "interim": INTERIM,
                "words": [
                    {
                        **ONE_WORD,
                        "words": [{"language": "en", "text": "a"}, {"language": "en", "text": "b"}],
                    }
                ],
            }
        ),
        _with_role_words({"interim": INTERIM, "words": [{**ONE_WORD, "event": "Vacancy"}]}),
    ],
)
def test_a_profile_that_does_not_fit_its_schema_is_refused(content: JsonValue) -> None:
    with pytest.raises(ValidationError):
        _artifact(content)


@pytest.mark.parametrize("namespace", ["https://example.invalid/one#", "urn:fictional:two:"])
def test_class_roles_follow_only_subclasses_and_ignore_label_edits(namespace: str) -> None:
    # Spec: regest-view-plan-2026-11-05 P1 + clarification: two unrelated profiles classify
    # their statements/parts transitively, with cycle protection, unchanged by label edits.
    written: JsonValue = {
        "evidence": {"classes": [MENTION]},
        "roles": {"statement": [f"{namespace}Claim"], "part": [f"{namespace}Piece"]},
    }
    profile = artifact_content_as(_artifact(written), ABOX_VIEW_SCHEMA, AboxView)
    other = "urn:fictional:other:"
    syntax = OxigraphRdfSyntax()
    for label in ("Original", "Renamed"):
        parsed = syntax.parse_turtle(
            f'''@prefix x: <{namespace}> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
x:Specific rdfs:subClassOf x:Middle .
x:Middle rdfs:subClassOf x:Claim, x:Specific .
x:Small rdfs:subClassOf x:Piece .
x:Both rdfs:subClassOf x:Specific, x:Small .
x:Misleading rdfs:subPropertyOf x:Claim .
x:Claim rdfs:label "{label}" .
<{other}Claim> rdfs:label "{label}" .
'''.encode(),
            maximum_triples=50,
        )
        ontology = ModelGraph(modules=(), triples=frozenset(parsed.triples), terms={})

        assert profile.classify([f"{namespace}Specific"], ontology) == frozenset({"statement"})
        assert profile.classify([f"{namespace}Small"], ontology) == frozenset({"part"})
        assert profile.classify([f"{namespace}Both"], ontology) == frozenset({"statement", "part"})
        assert profile.classify([f"{namespace}Claim"], ontology) == frozenset({"statement"})
        assert (
            profile.classify([f"{namespace}Misleading", f"{other}Claim"], ontology) == frozenset()
        )
        assert profile.classify([], ontology) == frozenset()


def test_an_existing_profile_needs_no_roles_and_keeps_its_stored_shape() -> None:
    # Spec: P1 revised contract preserves existing profiles and readers without migration.
    artifact = _artifact({"evidence": {"classes": [MENTION]}})
    profile = artifact_content_as(artifact, ABOX_VIEW_SCHEMA, AboxView)

    assert "roles" not in profile.model_dump(mode="json")
    assert (
        profile.classify([MENTION], ModelGraph(modules=(), triples=frozenset(), terms={})) == set()
    )


def test_the_fields_of_the_reading_contract_are_optional_kept_and_named() -> None:
    # Spec: document-view package 3 (contract of 25 Nov): a view declares its colour families, the
    # rows its Essentials show, its clause property, its document class, its mention classes, name
    # notes, the archive key and its entity layer's name, and (#256) the links that give a record's
    # words, and (16 Dec) the properties that state a kind; an older item reads without them, and
    # the data model must declare each term they name (package 1's term validation).
    written: JsonValue = {
        "evidence": {"classes": [MENTION]},
        "statements": {"content": [ASSERTS], "essentials": [YEAR], "clause": DERIVED},
        "families": [{"classes": [PLACE], "colour": "#7f8c8d"}],
        "entities": [{"classes": [PLACE], "colour": "#2c6fb0"}],
        "texts": {
            "classes": [PLACE],
            "document": [AMOUNT],
            "archive_title": [{"language": "de", "text": "Archiv"}],
        },
        "mentions": [MENTION],
        "entity_links": [ATTESTS],
        "word_links": [ATTESTS],
        "name_notes": ["proxy"],
        "kind_properties": [DERIVED],
        "entity_layer": [{"language": "de", "text": "Entitätsannotation"}],
    }
    profile = artifact_content_as(_artifact(written), ABOX_VIEW_SCHEMA, AboxView)

    assert _artifact(written).content == written
    named = {(term.place, term.iri) for term in profile.named_terms()}
    assert {
        ("statements.essentials", YEAR),
        ("statements.clause", DERIVED),
        ("families.classes", PLACE),
        ("texts.document", AMOUNT),
        ("mentions", MENTION),
        ("word_links", ATTESTS),
        ("kind_properties", DERIVED),
    } <= named
    assert _artifact({"evidence": {"classes": [MENTION]}}).content == {
        "evidence": {"classes": [MENTION]}
    }


def test_a_view_names_the_path_from_a_mention_to_its_entity_and_its_status_property() -> None:
    # Spec: the regest-view-mentions brief (9 Dec): where a data model has a claim name a mention,
    # the view reads the entity through the path its profile names, and shows a status the data
    # gives; the data model must declare the properties they name; an older item reads without.
    refers_to = "http://example.invalid/fictional#refersTo"
    candidate = "http://example.invalid/fictional#candidate"
    superseded_by = "http://example.invalid/fictional#supersededBy"
    written: JsonValue = {
        "evidence": {"classes": [MENTION]},
        "statements": {
            "content": [ASSERTS],
            "status": {"property": STATUS, "unmarked": [candidate]},
        },
        "mention_path": [refers_to, ATTESTS],
        "mention_successor": superseded_by,
    }
    profile = artifact_content_as(_artifact(written), ABOX_VIEW_SCHEMA, AboxView)

    assert _artifact(written).content == written
    named = {(term.place, term.iri, term.role) for term in profile.named_terms()}
    assert {
        ("mention_path", refers_to, "property"),
        ("mention_path", ATTESTS, "property"),
        ("mention_successor", superseded_by, "property"),
        ("statements.status.property", STATUS, "property"),
    } <= named
    with pytest.raises(ValidationError):
        _artifact({"evidence": {"classes": [MENTION]}, "mention_path": []})


def test_a_view_names_the_path_from_a_text_to_what_carries_its_date_and_archive() -> None:
    # Spec: the regest-header-citation brief (9 Dec): where a data model puts a text's date and
    # archive on what the text cites (RGO 0.17's source citation, rule 2.9), the header follows
    # the path its profile names; the data model must declare it; an older item reads without.
    cites = "http://example.invalid/fictional#cites"
    regest = "http://example.invalid/fictional#Regest"
    written: JsonValue = {
        "evidence": {"classes": [MENTION]},
        "texts": {"classes": [regest], "citation_path": [cites]},
    }
    profile = artifact_content_as(_artifact(written), ABOX_VIEW_SCHEMA, AboxView)

    assert _artifact(written).content == written
    named = {(term.place, term.iri, term.role) for term in profile.named_terms()}
    assert ("texts.citation_path", cites, "property") in named
    with pytest.raises(ValidationError):
        _artifact(
            {
                "evidence": {"classes": [MENTION]},
                "texts": {"classes": [regest], "citation_path": []},
            }
        )
