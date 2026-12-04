"""Search and concept reads of the bound reference vocabularies (mcp-endpoint.md, Reference
vocabularies): found through the project's bindings by role, matched in any language,
paged, within a budget, with a concept's neighbourhood. Fictional vocabularies only."""

from __future__ import annotations

import asyncio
import threading
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.api.mcp.tools.reference_vocabularies import (
    ReadReferenceConcept,
    ReadReferenceConceptInput,
    SearchReferenceInput,
    SearchReferenceVocabularies,
)
from dmw.content.process.bindings import BINDINGS_SCHEMA, ModuleKind
from dmw.content.process.reference_vocabularies import (
    REFERENCE_VOCABULARIES_ROLE,
    REFERENCE_VOCABULARIES_SCHEMA,
)
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.content.public.reviews import ReferenceSearch
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.term_alignment.vocabulary_index import ReferenceTermKind, vocabulary_index
from dmw.content.term_alignment.vocabulary_search import (
    ReferenceSearchPage,
    search_vocabularies,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from tests.content.fictional_definitions import new_reference
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ItemEdit
    from dmw.content.rdf.ports import ParsedTurtle
    from dmw.content.term_alignment.vocabulary_index import VocabularyIndex
    from dmw.kernel.refs import CollectionVersionRef

AUTHOR: Final = UserId.generate()
TAX: Final = "https://fictional.example/taxonomy#"
THES: Final = "https://fictional.example/thesaurus/"
TAXONOMY: Final = f"""@prefix tax: <{TAX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
<{TAX}> a owl:Ontology .
tax:Amt a owl:Class ; rdfs:label "Amt"@de .
tax:Kuriales_Amt a owl:Class ;
    rdfs:label "Kuriales Amt"@de ;
    rdfs:subClassOf tax:Amt ;
    skos:definition "Ein Amt an der fiktiven Kurie."@de .
tax:Schreiber a owl:Class ;
    rdfs:label "Schreiber"@de , "Scribe"@en ;
    skos:altLabel "Kopist"@de ;
    tax:form "scrib."@la , "scriptor"@la ;
    rdfs:subClassOf tax:Kuriales_Amt ;
    skos:definition "Ein Angehöriger der Kanzlei, der Reinschriften anfertigte."@de ;
    skos:example "Beispiel aus einem erfundenen Register."@de ;
    skos:editorialNote "Erfundene Notiz."@de .
tax:Bote a owl:Class ; rdfs:label "Bote"@de ; rdfs:subClassOf tax:Kuriales_Amt .
tax:hatAmt a owl:ObjectProperty ; rdfs:label "hat Amt"@de ; rdfs:range tax:Amt .
"""
THESAURUS: Final = f"""@prefix thes: <{THES}> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
thes:scheme a skos:ConceptScheme ; skos:prefLabel "Fictional thesaurus"@en .
thes:office a skos:Concept ; skos:prefLabel "Office"@en ; skos:inScheme thes:scheme ;
    skos:narrower thes:scribe .
thes:scribe a skos:Concept ; skos:prefLabel "Écrivain"@fr ; skos:altLabel "Scribe"@en ;
    skos:inScheme thes:scheme ; skos:exactMatch <{TAX}Schreiber> .
"""


def _index(name: str, turtle: str, triggers: tuple[str, ...] = ()) -> VocabularyIndex:
    parsed = OxigraphRdfSyntax().parse_turtle(turtle.encode(), maximum_triples=10_000)
    return vocabulary_index(name, f"{name}@1", parsed.triples, triggers, prefixes=parsed.prefixes)


def _search(query: str, **options: object) -> ReferenceSearchPage:
    indexes = (
        _index("Taxonomy", TAXONOMY, (f"{TAX}form",)),
        _index("Thesaurus", THESAURUS),
    )
    search = ReferenceSearch(
        query=query,
        vocabularies=cast("frozenset[str] | None", options.get("vocabularies")),
        kinds=cast("frozenset[ReferenceTermKind] | None", options.get("kinds")),
        offset=cast("int", options.get("offset", 0)),
        limit=cast("int", options.get("limit", 10)),
        maximum_characters=cast("int", options.get("maximum_characters", 10_000)),
    )
    return search_vocabularies(indexes, search)


def _iris(page: ReferenceSearchPage) -> list[JsonValue]:
    return [cast("dict[str, JsonValue]", card)["iri"] for card in page.cards]


def test_labels_rank_before_alternative_labels_and_accents_and_case_are_ignored() -> None:
    page = _search("SCRIBE")

    # The taxonomy's English label first, then the thesaurus's alternative label.
    assert _iris(page) == [f"{TAX}Schreiber", f"{THES}scribe"]
    first = cast("dict[str, JsonValue]", page.cards[0])
    assert first["matched"] == {"field": "label", "text": "Scribe@en"}
    assert first["parents"] == [{"iri": f"{TAX}Kuriales_Amt", "label": "Kuriales Amt"}]
    assert first["trigger_forms"] == ["scrib.@la", "scriptor@la"]
    assert _iris(_search("ecrivain")) == [f"{THES}scribe"]


def test_trigger_forms_local_names_and_definitions_match_too() -> None:
    assert _iris(_search("scrib.")) == [f"{TAX}Schreiber"]
    by_definition = cast("dict[str, JsonValue]", _search("Reinschriften").cards[0])
    assert by_definition["iri"] == f"{TAX}Schreiber"
    assert cast("dict[str, JsonValue]", by_definition["matched"])["field"] == "definition"
    assert _iris(_search("kanzlei reinschriften")) == [f"{TAX}Schreiber"], "every word"


def test_curies_retired_terms_and_the_matching_definition_show_on_cards() -> None:
    court = _index(
        "Court",
        f"""@prefix c: <{THES}court#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
c:clerk a skos:Concept ; skos:prefLabel "Clerk"@en ; owl:deprecated true ;
    dcterms:isReplacedBy c:notary .
c:notary a skos:Concept ; skos:prefLabel "Clerk"@en ;
    skos:definition "Ein Schreiber."@de , "One who writes deeds for the court."@en .
""",
    )

    def cards(query: str) -> list[dict[str, JsonValue]]:
        search = ReferenceSearch(query, None, None, 0, 10, 10_000)
        return [
            cast("dict[str, JsonValue]", c) for c in search_vocabularies((court,), search).cards
        ]

    assert [card["iri"] for card in cards("c:notary")] == [f"{THES}court#notary"]
    live, retired = cards("clerk")
    assert live["iri"] == f"{THES}court#notary", "the live term before the retired one"
    assert retired["deprecated"] is True
    assert retired["replaced_by"] == [f"{THES}court#notary"]
    assert cards("deeds")[0]["matched"] == {
        "field": "definition",
        "text": "One who writes deeds for the court.@en",
    }


def test_filters_by_vocabulary_and_kind() -> None:
    assert _iris(_search("scribe", vocabularies=frozenset({"Thesaurus"}))) == [f"{THES}scribe"]
    assert _iris(_search("amt", kinds=frozenset({ReferenceTermKind.OBJECT_PROPERTY}))) == [
        f"{TAX}hatAmt"
    ]
    concept = cast("dict[str, JsonValue]", _search("scribe").cards[1])
    assert concept["kind"] == "concept"
    assert concept["schemes"] == [f"{THES}scheme"]
    assert concept["parents"] == [{"iri": f"{THES}office", "label": "Office"}], "from narrower"


def test_pages_and_the_budget_cut_the_cards_but_never_the_first() -> None:
    whole = _search("amt")
    assert whole.total_matches == 3
    assert whole.next_offset is None

    paged = _search("amt", limit=1)
    assert paged.next_offset == 1
    assert _iris(_search("amt", offset=1, limit=1)) == [_iris(whole)[1]]

    tight = _search("amt", maximum_characters=10)
    assert len(tight.cards) == 1
    assert tight.cut_by_budget
    assert tight.next_offset == 1


async def _project(
    content: ContentModule, *, bind: bool = True, workspace_copy: bool = True
) -> CollectionVersionRef:
    """A project that binds a fictional taxonomy to the role, as the RG project does."""
    project = ProjectId.generate()
    vocabulary = await _merged(
        content,
        project,
        [CreateItem(_artifact("Fictional taxonomy", "markdown", f"```turtle\n{TAXONOMY}```\n"))],
    )
    vocabulary_id = new_reference(vocabulary, ProjectItemKind.ARTIFACT, "Fictional taxonomy")
    descriptor = await _merged(
        content,
        project,
        [
            CreateItem(
                _artifact(
                    "Reference vocabularies",
                    REFERENCE_VOCABULARIES_SCHEMA,
                    {
                        "vocabularies": [
                            {
                                "name": "Taxonomy",
                                "artifact": vocabulary_id.split("@")[0],
                                "trigger_properties": [f"{TAX}form"],
                                # Retired (RGC-14), still valid in older descriptors.
                                **(
                                    {"path": "fictional/taxonomy.ttl", "sha256": "0" * 64}
                                    if workspace_copy
                                    else {}
                                ),
                            }
                        ]
                    },
                )
            )
        ],
    )
    roles: dict[str, JsonValue] = {
        REFERENCE_VOCABULARIES_ROLE: new_reference(
            descriptor, ProjectItemKind.ARTIFACT, "Reference vocabularies"
        ).split("@")[0]
    }
    bindings: dict[str, JsonValue] = {
        "module": ModuleKind.PROJECT.value,
        "roles": roles if bind else {},
    }
    await _merged(content, project, [CreateItem(_artifact("Bindings", BINDINGS_SCHEMA, bindings))])
    return await content.project_content.latest_version(project)


def _artifact(name: str, schema: str, content: JsonValue) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": name,
            "description": f"The fictional {name.lower()}.",
            "media_type": "text/markdown" if schema == "markdown" else "application/json",
            "schema": schema,
            "derived_from": [],
            "content": content,
        }
    )


async def _merged(
    content: ContentModule, project: ProjectId, edits: list[ItemEdit]
) -> ChangeSetView:
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional change",
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Fictional."
    )
    return view


def _tool_context(content: ContentModule, version: CollectionVersionRef) -> ToolContext:
    """What the tools read of a Thread: its content version and the endpoint's limits."""
    return cast(
        "ToolContext",
        SimpleNamespace(
            content=content,
            threads=SimpleNamespace(
                settings=SimpleNamespace(
                    preparation=SimpleNamespace(estimated_characters_per_token=4)
                )
            ),
            loaded=SimpleNamespace(
                view=SimpleNamespace(bindings=SimpleNamespace(content_version=str(version)))
            ),
            settings=SimpleNamespace(
                maximum_search_results=50, maximum_tool_result_characters=60_000
            ),
        ),
    )


@pytest.mark.asyncio
async def test_the_tools_read_the_vocabulary_the_project_binds_by_role(
    content_module: ContentModule,
) -> None:
    version = await _project(content_module)
    context = _tool_context(content_module, version)

    found = await SearchReferenceVocabularies().run(context, SearchReferenceInput(query="kopist"))
    output = found.output.model_dump()
    assert [card["iri"] for card in output["cards"]] == [f"{TAX}Schreiber"]
    (summary,) = output["vocabularies"]
    assert summary["name"] == "Taxonomy"
    assert summary["terms"] == 5
    assert summary["version"] in found.references_read

    read = await ReadReferenceConcept().run(
        context, ReadReferenceConceptInput(iri=f"{TAX}Kuriales_Amt")
    )
    concept = cast("dict[str, JsonValue]", read.output.model_dump()["concept"])
    assert concept["parents"] == [{"iri": f"{TAX}Amt", "label": "Amt"}]
    assert concept["children"] == {
        "total": 2,
        "terms": [
            {"iri": f"{TAX}Bote", "label": "Bote"},
            {"iri": f"{TAX}Schreiber", "label": "Schreiber"},
        ],
    }
    schreiber = await ReadReferenceConcept().run(
        context, ReadReferenceConceptInput(iri=f"{TAX}Schreiber")
    )
    detail = cast("dict[str, JsonValue]", schreiber.output.model_dump()["concept"])
    assert detail["siblings"] == {"total": 1, "terms": [{"iri": f"{TAX}Bote", "label": "Bote"}]}
    assert detail["examples"] == ["Beispiel aus einem erfundenen Register.@de"]
    assert detail["notes"] == [{"property": "editorialNote", "text": "Erfundene Notiz.@de"}]
    missing = await ReadReferenceConcept().run(
        context, ReadReferenceConceptInput(iri=f"{TAX}Erfunden")
    )
    assert missing.output.model_dump()["concept"] is None


@pytest.mark.asyncio
async def test_a_project_without_the_role_has_nothing_to_search_and_a_wrong_name_is_an_error(
    content_module: ContentModule,
) -> None:
    unbound = _tool_context(content_module, await _project(content_module, bind=False))
    found = await SearchReferenceVocabularies().run(unbound, SearchReferenceInput(query="amt"))
    assert found.output.model_dump()["vocabularies"] == []
    assert found.output.model_dump()["cards"] == []

    bound = _tool_context(content_module, await _project(content_module))
    with pytest.raises(DmwError):
        await SearchReferenceVocabularies().run(
            bound, SearchReferenceInput(query="amt", vocabularies=["Not bound"])
        )


@pytest.mark.asyncio
async def test_first_readers_of_a_vocabulary_version_share_its_one_parse(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Concurrent first reads of one vocabulary version parse it once (BA10-05)."""
    version = await _project(content_module)
    parses: list[bytes] = []
    second_parse = threading.Event()
    parse_turtle = OxigraphRdfSyntax.parse_turtle

    def counted(syntax: OxigraphRdfSyntax, content: bytes, *, maximum_triples: int) -> ParsedTurtle:
        if b"Kuriales_Amt" in content:
            parses.append(content)
            if len(parses) == 1:
                second_parse.wait(0.5)  # a second parse would start meanwhile
            else:
                second_parse.set()
        return parse_turtle(syntax, content, maximum_triples=maximum_triples)

    monkeypatch.setattr(OxigraphRdfSyntax, "parse_turtle", counted)
    service = content_module.reference_vocabularies
    first, again = await asyncio.gather(service.bound(version), service.bound(version))

    assert len(parses) == 1
    assert first.indexes == again.indexes
    assert first.indexes[0] is again.indexes[0]


@pytest.mark.asyncio
@pytest.mark.parametrize("workspace_copy", [True, False], ids=["older descriptor", "without path"])
async def test_a_tool_reads_each_bound_vocabularys_turtle_by_its_artifact_version(
    content_module: ContentModule, *, workspace_copy: bool
) -> None:
    # TR-B1b-01: the vocabulary reaches a tool by reference, cut from its artifact by the one
    # rule that cuts it (`vocabulary_turtle`); a descriptor's path is read by nothing.
    version = await _project(content_module, workspace_copy=workspace_copy)

    (text,) = await content_module.reference_vocabularies.texts(version)

    assert text.name == "Taxonomy"
    assert text.turtle == TAXONOMY
    assert await content_module.reference_vocabularies.text_of(version, text.reference) == TAXONOMY
