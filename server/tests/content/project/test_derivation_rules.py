"""A project's derivation rules (checks.md DR-1 to DR-3; built provisionally, ADR-0048
Proposed): a versioned item whose CONSTRUCT the version's checks run after the reasoning, so
its shapes see what the rules derive; a shapes item names the shapes that judge the data as
recorded; an upstream pin fills a rule's query and a shapes graph's Turtle and keeps the
project's header. Fictional model, rules and data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import CheckedItemFile, version_checks
from dmw.content.project.derivation_rule_files import serialise_derivation_rule
from dmw.content.project.item_files import read_item_file
from dmw.content.project.rdf_item_files import RdfItemCodec, RdfItemLimits
from dmw.content.public.project import (
    CreateItem,
    DerivationRuleContent,
    FewShotExampleContent,
    OntologyModuleContent,
    ProjectItemKind,
    ShapesContent,
)
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.term_alignment.upstream_items import with_upstream_file
from dmw.kernel.checks import CheckKind, CheckStatus, InferenceMode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

AUTHOR: Final = UserId.generate()
EX: Final = FICTIONAL_NAMESPACE
MODEL: Final = (
    PREFIXES
    + """
ex:Reading a owl:Class .
ex:Claim a owl:Class ; rdfs:subClassOf ex:Reading .
ex:accepts a owl:ObjectProperty .
ex:status a owl:ObjectProperty .
"""
)
SHAPES: Final = (
    PREFIXES
    + """
ex:OneStatus a sh:NodeShape ; sh:targetClass ex:Claim ;
    sh:property [ sh:path ex:status ; sh:minCount 1 ; sh:maxCount 1 ] .
ex:StatusNotRecorded a sh:NodeShape ; sh:targetSubjectsOf ex:status ;
    sh:property [ sh:path ex:status ; sh:maxCount 0 ] .
"""
)
STATUS_RULE: Final = f"""PREFIX ex: <{EX}>
CONSTRUCT {{ ?reading ex:status ?status }} WHERE {{
  ?reading a ex:Reading .
  BIND (IF(EXISTS {{ ?decision ex:accepts ?reading }}, ex:validated, ex:candidate) AS ?status)
}}"""
DATA: Final = PREFIXES + "ex:claim-1 a ex:Claim .\nex:claim-2 a ex:Claim .\n"
CODEC: Final = RdfItemCodec(
    syntax=OxigraphRdfSyntax(),
    limits=RdfItemLimits(maximum_item_bytes=1_000_000, maximum_item_triples=10_000),
)


def _rule(name: str, sparql: str = STATUS_RULE) -> DerivationRuleContent:
    return DerivationRuleContent(kind="derivation_rule", name=name, sparql=sparql)


def _shapes(recorded: tuple[str, ...] = (f"{EX}StatusNotRecorded",)) -> ShapesContent:
    return ShapesContent(
        kind="shapes",
        name="One derived status",
        turtle=SHAPES,
        inference=InferenceMode.OWL_2_RL,
        recorded_shapes=recorded,
    )


@pytest.mark.asyncio
async def test_a_versions_shapes_see_what_its_derivation_rules_derive(
    content_module: ContentModule,
) -> None:
    content = content_module
    project = ProjectId.generate()
    example = FewShotExampleContent(
        kind="few_shot_example",
        name="Two claims",
        input_text="Two fictional claims, neither decided.",
        source=None,
        output_turtle=DATA,
        notes="",
        tags=(),
    )

    async def merged(edits: list[CreateItem]) -> CheckStatus:
        view = await content.project_change_sets.propose_change_set(
            project_id=project,
            title="Fictional",
            edits=edits,
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )
        await content.change_sets.merge_change_set(
            view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="."
        )
        version = await content.project_content.latest_version(project)
        report = (await content.project_change_sets.model_version_checks(version)).model
        return next(r for r in report.results if r.kind is CheckKind.SHAPES).status

    without_rule = await merged(
        [
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=MODEL)),
            CreateItem(_shapes()),
            CreateItem(example),
        ]
    )
    with_rule = await merged([CreateItem(_rule("Reading status"))])

    assert without_rule is CheckStatus.FAILED
    assert with_rule is CheckStatus.PASSED


def test_a_rule_file_is_its_query_under_a_comment_header() -> None:
    item_id = ItemId.generate()
    stored = serialise_derivation_rule(
        item_id, _rule("Reading status", STATUS_RULE.replace("\n", "\r\n"))
    )

    assert stored.decode().startswith(
        f"# dmw-derivation-rule/1\n# item_id: {item_id}\n# name: Reading status\n\nPREFIX"
    )
    read = read_item_file(stored)
    assert read.item_id == item_id
    assert read.content == _rule("Reading status")


def test_a_version_runs_its_rules_in_the_order_of_their_names() -> None:
    items = [
        CheckedItemFile(ProjectItemKind.DERIVATION_RULE, item_id, f"{item_id}@{blob}", stored)
        for name, blob in (("b second", "b" * 40), ("a first", "a" * 40))
        for item_id in (ItemId.generate(),)
        for stored in (serialise_derivation_rule(item_id, _rule(name)),)
    ]

    checks = version_checks(items)

    assert [rule.name for rule in checks.derivation_rules] == [
        items[1].reference,
        items[0].reference,
    ]
    assert checks.model_request().derivation_rules == checks.derivation_rules


def test_a_shapes_item_keeps_the_shapes_that_judge_the_recorded_graph() -> None:
    item_id = ItemId.generate()
    stored = CODEC.serialise(item_id, _shapes()).content
    plain = CODEC.serialise(item_id, _shapes(())).content

    assert f"# recorded_shapes: {EX}StatusNotRecorded\n".encode() in stored
    assert b"recorded_shapes" not in plain
    read = read_item_file(stored).content
    assert isinstance(read, ShapesContent)
    assert read.recorded_shapes == (f"{EX}StatusNotRecorded",)
    (check,) = (
        version_checks(
            [CheckedItemFile(ProjectItemKind.SHAPES, item_id, f"{item_id}@{'c' * 40}", stored)]
        )
        .model_request()
        .shapes_checks
    )
    assert check.recorded_shapes == (f"{EX}StatusNotRecorded",)


def test_an_upstream_file_fills_the_query_or_graph_and_the_header_stays_the_projects() -> None:
    upstream_shapes = SHAPES.replace("ex:OneStatus", "ex:OneCurrentStatus")
    upstream_rule = STATUS_RULE.replace("ex:candidate", "ex:open")

    shapes = with_upstream_file("shapes", _shapes(), upstream_shapes)
    rule = with_upstream_file("rule", _rule("Reading status"), upstream_rule)

    assert shapes == _shapes().model_copy(update={"turtle": upstream_shapes})
    assert rule == _rule("Reading status", upstream_rule)
