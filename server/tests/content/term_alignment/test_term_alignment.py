"""Term alignment against bound reference vocabularies (checks.md TA): a library's model
shapes check a pinning project, read the bound vocabulary and the change context as named
graphs, and fire for the terms a change set adds only; the review reads each mapped pair.
Fictional vocabularies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import BINDINGS_SCHEMA, ModuleKind
from dmw.content.process.reference_vocabularies import (
    REFERENCE_VOCABULARIES_ROLE,
    REFERENCE_VOCABULARIES_SCHEMA,
)
from dmw.content.process.term_properties import TERM_PROPERTIES_SCHEMA
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import (
    CreateItem,
    OntologyModuleContent,
    ProjectItemKind,
    ReplaceItem,
    ShapesContent,
)
from dmw.content.public.reviews import CandidateState
from dmw.content.term_alignment.upstream_modules import (
    UPSTREAM_MODULES_ROLE,
    UPSTREAM_MODULES_SCHEMA,
)
from dmw.kernel.checks import CannotRunReason, CheckStatus
from dmw.kernel.dmw_terms import CHANGE_CONTEXT_GRAPH, REFERENCE_VOCABULARIES_GRAPH
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.content.fictional_definitions import new_reference
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ItemEdit
    from dmw.kernel.checks import CheckResult

pytestmark = pytest.mark.asyncio

AUTHOR: Final = UserId.generate()
MODEL: Final = "https://fictional.example/model#"
REFERENCE: Final = "https://fictional.example/reference#"
SHAPES_NAME: Final = "Fictional alignment shapes"
MODULE_NAME: Final = "Fictional events"
PREFIXES: Final = f"""@prefix ex: <{MODEL}> .
@prefix ref: <{REFERENCE}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
"""
# A stand-in for the library's reviewed alignment shapes: a new term sharing a trigger form
# with a reference concept it does not map to (AL-3).
ALIGNMENT_SHAPES: Final = f"""{PREFIXES}
ex:SharedTrigger a sh:NodeShape ;
    sh:targetClass owl:Class ;
    sh:sparql [
        sh:message "{{$this}} shares {{?form}} with {{?concept}} but maps to it nowhere." ;
        sh:select '''
            SELECT $this ?form ?concept WHERE {{
                GRAPH <{CHANGE_CONTEXT_GRAPH}> {{
                    $this a <https://w3id.org/hisqu/dmw/terms#NewTerm> .
                    ?ownTrigger a <https://w3id.org/hisqu/dmw/terms#TriggerProperty> .
                }}
                $this ?ownTrigger ?form .
                GRAPH <{REFERENCE_VOCABULARIES_GRAPH}> {{
                    ?referenceTrigger a <https://w3id.org/hisqu/dmw/terms#TriggerProperty> .
                    ?concept ?referenceTrigger ?referenceForm .
                }}
                FILTER(LCASE(STR(?form)) = LCASE(STR(?referenceForm)))
                FILTER NOT EXISTS {{
                    $this <http://www.w3.org/2004/02/skos/core#closeMatch>
                        | <http://www.w3.org/2004/02/skos/core#exactMatch> ?concept
                }}
            }}''' ;
    ] .
"""
BASE_MODULE: Final = f"""{PREFIXES}
ex:trigger a owl:AnnotationProperty .
ex:Harvest a owl:Class ; ex:trigger "harv."@la .
"""
FEAST: Final = """
ex:Feast a owl:Class ;
    rdfs:label "Feast"@en ;
    rdfs:subClassOf ex:Event ;
    skos:definition "A day of celebration."@en ;
    ex:trigger "fest."@la .
[] a owl:Axiom ;
    owl:annotatedSource ex:Feast ;
    owl:annotatedProperty ex:trigger ;
    owl:annotatedTarget "fest."@la ;
    <https://w3id.org/hisqu/dmw/terms#attestedIn> "fictional-segment" .
"""
REFERENCE_VOCABULARY: Final = f"""# Fictional reference vocabulary

Consulted, never imported.

```turtle
{PREFIXES}
ref:Ernte a owl:Class ; ref:form "harv."@la .
ref:Fest a owl:Class ;
    rdfs:label "Fest"@de ;
    rdfs:subClassOf ref:Brauch ;
    skos:definition "Ein Festtag, auch ein Markttag."@de ;
    ref:form "Fest."@la .
```
"""


def _artifact(
    name: str, schema: str, content: JsonValue, *, markdown: bool = False
) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": name,
            "description": f"The fictional {name.lower()}.",
            "media_type": "text/markdown" if markdown else "application/json",
            "schema": schema,
            "derived_from": [],
            "content": content,
        }
    )


def _module(turtle: str) -> OntologyModuleContent:
    return OntologyModuleContent(kind="ontology_module", name=MODULE_NAME, turtle=turtle)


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


async def _project(
    content: ContentModule,
    *,
    vocabulary_artifact: str | None = None,
    vocabulary_text: str = REFERENCE_VOCABULARY,
    bind_role_to_module: bool = False,
    upstream_pins: ItemId | None = None,
) -> tuple[ProjectId, ItemId]:
    """A library holding the alignment shapes, and a project that pins it and binds a
    reference vocabulary and its term properties. `bind_role_to_module` binds the role to an
    item that exists but is no artifact; `upstream_pins` binds an empty pins artifact."""
    library = ProjectId.generate()
    await _merged(
        content,
        library,
        [
            CreateItem(_artifact("Library bindings", BINDINGS_SCHEMA, {"module": "library"})),
            CreateItem(ShapesContent(kind="shapes", name=SHAPES_NAME, turtle=ALIGNMENT_SHAPES)),
        ],
    )
    library_version = await content.project_content.latest_version(library)
    project = ProjectId.generate()
    view = await _merged(
        content,
        project,
        [
            CreateItem(_module(BASE_MODULE)),
            CreateItem(
                _artifact(
                    "Term properties",
                    TERM_PROPERTIES_SCHEMA,
                    {"roles": {"trigger": [f"{MODEL}trigger"]}},
                )
            ),
            CreateItem(
                _artifact("Reference vocabulary", "markdown", vocabulary_text, markdown=True)
            ),
        ],
    )
    module = ItemId.parse(
        new_reference(view, ProjectItemKind.ONTOLOGY_MODULE, MODULE_NAME).split("@")[0]
    )
    properties = new_reference(view, ProjectItemKind.ARTIFACT, "Term properties").split("@")[0]
    vocabulary = new_reference(view, ProjectItemKind.ARTIFACT, "Reference vocabulary").split("@")[0]
    descriptor = _artifact(
        "Reference vocabularies",
        REFERENCE_VOCABULARIES_SCHEMA,
        {
            "vocabularies": [
                {
                    "name": "Fictional reference",
                    "artifact": vocabulary_artifact or vocabulary,
                    "path": "fictional/reference.ttl",
                    "sha256": "0" * 64,
                    "trigger_properties": [f"{REFERENCE}form"],
                }
            ]
        },
    )
    pins = [] if upstream_pins is None else [CreateItem(_pins(), item_id=upstream_pins)]
    view = await _merged(content, project, [CreateItem(descriptor), *pins])
    descriptor_id = new_reference(view, ProjectItemKind.ARTIFACT, "Reference vocabularies").split(
        "@"
    )[0]
    bindings = _artifact(
        "Project bindings",
        BINDINGS_SCHEMA,
        {
            "module": ModuleKind.PROJECT.value,
            "libraries": {str(library): str(library_version)},
            "roles": {
                REFERENCE_VOCABULARIES_ROLE: str(module) if bind_role_to_module else descriptor_id,
                "term_properties": properties,
                **({} if upstream_pins is None else {UPSTREAM_MODULES_ROLE: str(upstream_pins)}),
            },
        },
    )
    await _merged(content, project, [CreateItem(bindings)])
    return project, module


def _alignment_result(view: ChangeSetView) -> CheckResult:
    assert view.check_run is not None
    (result,) = (
        result for result in view.check_run.report.results if result.kind.value == "shapes"
    )
    return result


async def test_library_shapes_flag_only_the_new_term_that_shares_a_reference_trigger(
    content_module: ContentModule,
) -> None:
    project, module = await _project(content_module)

    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add a feast",
        edits=[ReplaceItem(module, _module(BASE_MODULE + FEAST))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    result = _alignment_result(view)
    assert result.status is CheckStatus.FAILED
    # ex:Harvest shares "harv." with ref:Ernte too, but it is no new term.
    (finding,) = result.findings
    assert finding.focus == f"<{MODEL}Feast>"
    assert f"{REFERENCE}Fest" in finding.message


async def test_a_mapping_satisfies_the_shape_and_the_review_shows_both_definitions(
    content_module: ContentModule,
) -> None:
    project, module = await _project(content_module)
    mapped = BASE_MODULE + FEAST + f"ex:Feast skos:closeMatch <{REFERENCE}Fest> .\n"

    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add a mapped feast",
        edits=[ReplaceItem(module, _module(mapped))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    alignments = await content_module.term_alignments.change_set_alignments(
        view.record.change_set_id
    )

    assert _alignment_result(view).status is CheckStatus.PASSED
    assert alignments.vocabularies == ("Fictional reference",)
    (alignment,) = alignments.alignments
    assert alignment.term.iri == f"{MODEL}Feast"
    assert alignment.term.definition == "A day of celebration."
    (mapping,) = alignment.mappings
    assert (mapping.relation, mapping.target) == ("closeMatch", f"{REFERENCE}Fest")
    assert mapping.concept is not None
    assert mapping.concept.term.definition == "Ein Festtag, auch ein Markttag."
    assert mapping.concept.term.parents == (f"{REFERENCE}Brauch",)
    (trigger,) = alignment.triggers
    assert (trigger.form, trigger.attested_in) == ("fest.", ("fictional-segment",))


async def test_an_unreadable_reference_vocabulary_makes_the_checks_cannot_run(
    content_module: ContentModule,
) -> None:
    project, module = await _project(content_module, vocabulary_artifact=str(ItemId.generate()))

    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add a feast",
        edits=[ReplaceItem(module, _module(BASE_MODULE + FEAST))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    result = _alignment_result(view)
    assert result.status is CheckStatus.CANNOT_RUN
    assert result.cannot_run_reason is CannotRunReason.INVALID_INPUT
    assert "the artifact it names does not exist" in result.summary


async def test_a_role_bound_to_an_unreadable_artifact_makes_the_checks_cannot_run(
    content_module: ContentModule,
) -> None:
    project, module = await _project(content_module, bind_role_to_module=True)

    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add a feast",
        edits=[ReplaceItem(module, _module(BASE_MODULE + FEAST))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    result = _alignment_result(view)
    assert result.status is CheckStatus.CANNOT_RUN
    assert "the artifact bound to the role does not exist" in result.summary


async def test_a_crlf_vocabulary_is_read(content_module: ContentModule) -> None:
    project, module = await _project(
        content_module, vocabulary_text=REFERENCE_VOCABULARY.replace("\n", "\r\n")
    )

    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add a feast",
        edits=[ReplaceItem(module, _module(BASE_MODULE + FEAST))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    assert _alignment_result(view).status is CheckStatus.FAILED


async def test_the_review_lists_a_vocabulary_that_does_not_parse(
    content_module: ContentModule,
) -> None:
    project, module = await _project(
        content_module, vocabulary_text="```turtle\nref:Broken a .\n```\n"
    )
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add a feast",
        edits=[ReplaceItem(module, _module(BASE_MODULE + FEAST))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    alignments = await content_module.term_alignments.change_set_alignments(
        view.record.change_set_id
    )

    (problem,) = alignments.problems
    assert problem.startswith("Fictional reference: ")
    assert [alignment.term.iri for alignment in alignments.alignments] == [f"{MODEL}Feast"]


UPSTREAM_FEAST: Final = f"""{PREFIXES}
@prefix up: <https://fictional.example/upstream#> .
up:Feast a owl:Class ; rdfs:label "Feast"@en ; ex:trigger "fest."@la .
"""


def _pins(*modules: ItemId, commit: str = "a" * 40, item_sha256: str = "1" * 64) -> ArtifactContent:
    pins: list[JsonValue] = [
        {
            "module": str(module),
            "repository": "https://fictional.example/upstream.git",
            "commit": commit,
            "path": "src/feast.ttl",
            "sha256": "0" * 64,
            "item_sha256": item_sha256,
        }
        for module in modules
    ]
    return _artifact("Upstream modules", UPSTREAM_MODULES_SCHEMA, {"modules": pins})


async def test_an_imported_upstream_module_brings_its_terms_past_the_alignment_rules(
    content_module: ContentModule,
) -> None:
    """OMQ-8: a pinned upstream term is not a new term in the change set that pins it."""
    pins = ItemId.generate()
    project, _module_id = await _project(content_module, upstream_pins=pins)
    upstream = ItemId.generate()

    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Import the fictional upstream module",
        edits=[
            CreateItem(_module(UPSTREAM_FEAST), item_id=upstream),
            ReplaceItem(pins, _pins(upstream)),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    alignments = await content_module.term_alignments.change_set_alignments(
        view.record.change_set_id
    )

    assert _alignment_result(view).status is CheckStatus.PASSED
    assert alignments.alignments == ()


async def test_an_upstream_module_without_its_pin_or_edited_locally_gets_the_rules(
    content_module: ContentModule,
) -> None:
    pins = ItemId.generate()
    project, _module_id = await _project(content_module, upstream_pins=pins)
    upstream = ItemId.generate()
    unpinned = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add the module, no pin",
        edits=[CreateItem(_module(UPSTREAM_FEAST), item_id=ItemId.generate())],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await _merged(
        content_module,
        project,
        [
            CreateItem(_module(UPSTREAM_FEAST), item_id=upstream),
            ReplaceItem(pins, _pins(upstream)),
        ],
    )
    fair = 'up:Fair a owl:Class ; ex:trigger "Fest."@la .\n'

    edited = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add a term to the pinned module, pin unchanged",
        edits=[ReplaceItem(upstream, _module(UPSTREAM_FEAST + fair))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    rehashed = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add a term to the pinned module and record the edited item's hash",
        edits=[
            ReplaceItem(upstream, _module(UPSTREAM_FEAST + fair)),
            ReplaceItem(pins, _pins(upstream, item_sha256="2" * 64)),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    repinned = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Repin the module with the new term",
        edits=[
            ReplaceItem(upstream, _module(UPSTREAM_FEAST + fair)),
            ReplaceItem(pins, _pins(upstream, commit="b" * 40)),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    assert _alignment_result(unpinned).status is CheckStatus.FAILED
    (finding,) = _alignment_result(edited).findings
    assert finding.focus == "<https://fictional.example/upstream#Fair>"
    (finding,) = _alignment_result(rehashed).findings
    assert finding.focus == "<https://fictional.example/upstream#Fair>"
    assert _alignment_result(repinned).status is CheckStatus.PASSED


# OMQ-8: a pinned upstream module's terms are its owner's in the change that adds its pin, so the
# duplicate matcher proposes none (W3C OWL-Time drew 40 and stopped every RG load at a curator's
# look, 3 Nov); the same module added without its pin is still matched.
async def test_a_pinned_upstream_module_draws_no_duplicate_proposals(
    content_module: ContentModule,
) -> None:
    pins, upstream, up = ItemId.generate(), ItemId.generate(), "https://fictional.example/up#"
    project, _module_id = await _project(content_module, upstream_pins=pins)
    harvests = _module(f'{PREFIXES}<{up}Harvests> a owl:Class ; rdfs:label "Harvests"@en .')
    proposed = []
    pinned: list[ItemEdit] = [
        CreateItem(harvests, item_id=upstream),
        ReplaceItem(pins, _pins(upstream)),
    ]
    for edits in ([CreateItem(harvests, item_id=ItemId.generate())], pinned):
        view = await content_module.project_change_sets.propose_change_set(
            project_id=project, title="Add", edits=edits, actor=AUTHOR, admit_pins=admit_any_pins
        )
        listing = await content_module.candidates.list_candidates(view.record.change_set_id)
        candidates = [entry.candidate for entry in listing.candidates]
        proposed.append({(c.term, c.target) for c in candidates if c.state is CandidateState.OPEN})

    assert (f"{up}Harvests", f"{MODEL}Harvest") in proposed[0]
    assert proposed[1] == set()
