"""Spec: V14 and Johannes's decisions of 28 Oct, evening: a release of an ontology module is
made from one merged model version and passes its gate there (reasoning, consistency, SHACL,
competency questions) or is not made. Its artefacts follow ODK: base is the module as the
project holds it; the main artefact is the same authored axioms without closure (ODK
`primary_release: base`; package ontology-modules, built provisionally, awaiting acceptance);
full is base with the closure the checks reason on written in; for an ontology with modules,
its core and each module are artefacts of their own, the module importing the core's version;
beside them the shapes, the questions with their results, the gate's report and the
documentation the review confirmed, at the target's paths. Fictional ontology only."""

from __future__ import annotations

import json
import warnings
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import Graph
from rdflib.compare import isomorphic

from dmw.content.public.process import ArtifactContent, ArtifactMediaType
from dmw.content.public.project import (
    BooleanExpectedResult,
    CompetencyQuestionContent,
    CreateItem,
    OntologyModuleContent,
    ProjectItemKind,
    ReleaseRecord,
    ReplaceItem,
    ShapesContent,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import PreparedRelease
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

AUTHOR: Final = UserId.generate()
MODULE: Final = (
    PREFIXES
    + """@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
<http://example.invalid/fictional> a owl:Ontology ;
    owl:versionIRI <http://example.invalid/fictional/2.1.0> ;
    owl:versionInfo "2.1.0" ;
    rdfs:label "Fictional ontology"@en ;
    skos:changeNote "2.1.0: monks live in monasteries."@en .
ex:Person a owl:Class ; rdfs:label "Person"@en .
ex:Monk a owl:Class ; rdfs:label "Monk"@en ; rdfs:subClassOf ex:Person .
ex:Abbot a owl:Class ; rdfs:label "Abbot"@en ; rdfs:subClassOf ex:Monk ,
    [ a owl:Restriction ; owl:onProperty ex:livesIn ; owl:someValuesFrom ex:Monastery ] .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en .
ex:livesIn a owl:ObjectProperty ; rdfs:label "lives in"@en .
ex:hildebrand a ex:Abbot .
<http://example.invalid/fictional/display>
    <http://purl.org/dc/terms/isPartOf> <http://example.invalid/fictional> .
ex:shownAs a owl:AnnotationProperty ; rdfs:label "shown as"@en ;
    rdfs:isDefinedBy <http://example.invalid/fictional/display> .
ex:Monk ex:shownAs "monk" .
"""
)
LABEL_SHAPES: Final = (
    PREFIXES + "ex:LabelShape a sh:NodeShape ; sh:targetClass owl:Class ;\n"
    "    sh:property [ sh:path rdfs:label ; sh:minCount 1 ] .\n"
)
ABBOT_IS_A_PERSON: Final = (
    f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\nPREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
    "ASK { ex:Abbot rdfs:subClassOf ex:Person }"
)
TARGET: Final[JsonValue] = {
    "repository": "fictional/site",
    "base_branch": "main",
    "branch": "release/{version}",
    "dry_run": True,
    "files": {
        "main": ["onto.ttl", "onto/{version}.ttl"],
        "main_jsonld": ["onto.jsonld", "onto/{version}.jsonld"],
        "main_rdfxml": ["onto.rdf", "onto/{version}.rdf"],
        "base": ["onto/{version}-base.ttl"],
        "module": ["onto/{module}.ttl", "onto/{module}/{version}.ttl"],
        "full": ["onto/{version}-full.ttl"],
        "shapes": ["onto/{version}-shapes.ttl"],
        "questions": ["onto/{version}-cqs.json"],
        "question_page": ["onto/{version}-cqs.html"],
        "report": ["onto/{version}-report.md"],
        "documentation": ["onto/index.html"],
    },
}
RECORD: Final = ReleaseRecord(thread_id="fictional-thread", model_version="fictional@version")


async def _merged(
    content: ContentModule, *, expected: bool, project: ProjectId | None = None
) -> tuple[CollectionVersionRef, VersionRef, VersionRef]:
    """A merged version with the module, its shapes, one question and the target; the
    module's and the target's versions in it."""
    project = project or ProjectId.generate()
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional ontology to release",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=MODULE)),
            CreateItem(ShapesContent(kind="shapes", name="Labels", turtle=LABEL_SHAPES)),
            CreateItem(
                CompetencyQuestionContent(
                    kind="competency_question",
                    question="Is an abbot a person?",
                    sparql=ABBOT_IS_A_PERSON,
                    example_answer=None,
                    expected_result=BooleanExpectedResult(kind="boolean", value=expected),
                    tags=(),
                )
            ),
            CreateItem(
                ArtifactContent(
                    kind="artifact",
                    name="Publication",
                    media_type=ArtifactMediaType.JSON,
                    schema="dmw-ontology-publication/1",
                    derived_from=(),
                    content=TARGET,
                    description="Where a release of the fictional ontology goes.",
                )
            ),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    version = await content.project_content.latest_version(project)
    listing = await content.project_content.list_items(version, offset=0, limit=50)
    by_kind = {item.kind: item.reference for item in listing.items}
    return version, by_kind[ProjectItemKind.ONTOLOGY_MODULE], by_kind[ProjectItemKind.ARTIFACT]


async def _prepare(content: ContentModule, *, expected: bool) -> PreparedRelease:
    version, module, target = await _merged(content, expected=expected)
    return await content.ontology_releases.prepare(
        version=version,
        module=module,
        target=target,
        documentation=b"<html>docs</html>",
        record=RECORD,
    )


@pytest.mark.asyncio
async def test_a_release_holds_odk_artefacts_at_the_targets_paths(
    content_module: ContentModule,
) -> None:
    release = await _prepare(content_module, expected=True)
    files = {file.path: file for file in release.files}

    assert release.header.version == "2.1.0"
    assert release.branch == "release/2.1.0"
    assert set(files) == {
        "onto.ttl",
        "onto/2.1.0.ttl",
        "onto.jsonld",
        "onto/2.1.0.jsonld",
        "onto.rdf",
        "onto/2.1.0.rdf",
        "onto/2.1.0-base.ttl",
        "onto/core.ttl",
        "onto/core/2.1.0.ttl",
        "onto/display.ttl",
        "onto/display/2.1.0.ttl",
        "onto/2.1.0-full.ttl",
        "onto/2.1.0-shapes.ttl",
        "onto/2.1.0-cqs.json",
        "onto/2.1.0-cqs.html",
        "onto/2.1.0-report.md",
        "onto/index.html",
    }
    full = files["onto/2.1.0-full.ttl"].content.decode()
    base = files["onto/2.1.0-base.ttl"].content.decode()
    main = files["onto.ttl"].content.decode()
    core = files["onto/core/2.1.0.ttl"].content.decode()
    display = files["onto/display/2.1.0.ttl"].content.decode()
    # Main is the module as authored, its display module included, so every term's IRI
    # resolves to a document that holds it; full adds what reasoning entails, as ordinary
    # triples; the core alone holds no display term.
    assert "ex:shownAs" in base
    assert "ex:shownAs" in main
    assert "ex:Person" not in main[main.index("ex:Abbot a owl:Class") :].split(" .\n", 1)[0]
    assert "shownAs" not in core
    # Each part has one header of its own; the module stands on the core's version.
    for part in (main, core, display):
        assert part.count("owl:Ontology") == 1
    assert "<http://example.invalid/fictional/core/2.1.0>" in core
    assert "<http://example.invalid/fictional/core/2.1.0>" in display
    assert "ex:shownAs" in display
    assert files["onto/display.ttl"].content == files["onto/display/2.1.0.ttl"].content
    abbot = full[full.index("ex:Abbot a owl:Class") :].split(" .\n", 1)[0]
    assert "ex:Person" in abbot
    assert "ex:Person" not in base[base.index("ex:Abbot") :].split(" .\n", 1)[0]
    assert files["onto/index.html"].content == b"<html>docs</html>"
    # Published files are plain Turtle: DMW's item header stays in DMW.
    assert not base.startswith("#")
    assert not files["onto/2.1.0-shapes.ttl"].content.startswith(b"#")
    questions = json.loads(files["onto/2.1.0-cqs.json"].content)
    assert [
        (q["question"]["en"], q["inference"], q["result"]["status"]) for q in questions["questions"]
    ] == [("Is an abbot a person?", "owl_2_rl", "pass")]
    report = files["onto/2.1.0-report.md"].content.decode()
    assert "Result: **pass**" in report
    assert "reasonable" in report
    assert "2.1.0: monks live in monasteries." in release.body
    assert "`onto/2.1.0-full.ttl`" in release.body


@pytest.mark.asyncio
async def test_the_main_artefact_in_json_ld_and_rdf_xml_is_the_main_graph(
    content_module: ContentModule,
) -> None:
    # The ontology's IRI serves each syntax a client asks for; every one is the same graph.
    release = await _prepare(content_module, expected=True)
    files = {file.path: file.content for file in release.files}
    main = Graph().parse(data=files["onto/2.1.0.ttl"], format="turtle")

    for path, syntax in (
        ("onto.jsonld", "json-ld"),
        ("onto/2.1.0.jsonld", "json-ld"),
        ("onto.rdf", "xml"),
        ("onto/2.1.0.rdf", "xml"),
    ):
        with warnings.catch_warnings():
            # rdflib's own JSON-LD parser, not the release's files.
            warnings.filterwarnings("ignore", "ConjunctiveGraph is deprecated", DeprecationWarning)
            parsed = Graph().parse(data=files[path], format=syntax)
        assert isomorphic(parsed, main), path


@pytest.mark.asyncio
async def test_a_release_made_again_has_the_same_bytes(content_module: ContentModule) -> None:
    # The publish step runs again after a stop and finds its branch by these very files.
    version, module, target = await _merged(content_module, expected=True)

    made = [
        await content_module.ontology_releases.prepare(
            version=version, module=module, target=target, documentation=b"<html/>", record=RECORD
        )
        for _ in range(3)
    ]

    assert len({tuple((file.path, file.sha256) for file in release.files) for release in made}) == 1
    full = next(file for file in made[0].files if file.path == "onto/2.1.0-full.ttl")
    assert b"owl:Restriction" in full.content


@pytest.mark.asyncio
async def test_a_version_whose_checks_fail_is_not_released(
    content_module: ContentModule,
) -> None:
    with pytest.raises(DmwError) as refused:
        await _prepare(content_module, expected=False)

    assert refused.value.code is ErrorCode.ONTOLOGY_RELEASE_CHECKS_FAILED


@pytest.mark.asyncio
async def test_a_module_version_the_checked_version_does_not_hold_is_not_released(
    content_module: ContentModule,
) -> None:
    # BA16-03: a step pinned to an earlier module version, at a later content version whose
    # gate checked a different module.
    content = content_module
    project = ProjectId.generate()
    _, old_module, target = await _merged(content, expected=True, project=project)
    newer = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="The module, changed",
        edits=[
            ReplaceItem(
                item_id=old_module.item_id,
                content=OntologyModuleContent(
                    kind="ontology_module",
                    name="Core",
                    turtle=MODULE + 'ex:Prior a owl:Class ; rdfs:label "Prior"@en .\n',
                ),
            )
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        newer.record.change_set_id, reviewed_head=newer.diff.head, actor=AUTHOR, reason="Next."
    )
    latest = await content.project_content.latest_version(project)

    with pytest.raises(DmwError) as refused:
        await content.ontology_releases.prepare(
            version=latest,
            module=old_module,
            target=target,
            documentation=b"<html/>",
            record=RECORD,
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["field"] == "module"
