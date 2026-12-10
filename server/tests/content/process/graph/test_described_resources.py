"""The process graph describes every versioned resource of a process, not only its definitions
(audit Q08), and follows what an older pinned version reads (process-governance.md PG-2).
Seed and fictional items only."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

import pytest

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import KIND_CLASSES
from dmw.content.process.graph.process_graph import ProcessGraphInput, process_graph
from dmw.content.process.graph.resource_triples import described_resource
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.workflows import (
    SequenceStructure,
    StepStart,
    StepUse,
    WorkflowContent,
    WorkflowRole,
)
from dmw.content.project.competency_question_files import serialise_competency_question
from dmw.content.project.derivation_rule_files import serialise_derivation_rule
from dmw.content.project.item_contents import CompetencyQuestionContent, DerivationRuleContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.checks import CheckStatus
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.content.process.graph.process_graph_inputs import fictional_library, seed_resources
from tests.content.process.graph.process_shape_cases import (
    EVERY_KIND_CURATED,
    HEAD,
    IRIS,
    PROJECT,
    new_version,
    report_on,
    result_of,
)

if TYPE_CHECKING:
    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.graph.resource_triples import (
        DescribedResource,
    )
    from dmw.kernel.config import DmwSettings


def _graph(
    versions: tuple[ProcessItemVersion, ...] = (),
    resources: tuple[DescribedResource, ...] = (),
    pinned: dict[VersionRef, ProcessContent | None] | None = None,
) -> str:
    return process_graph(
        ProcessGraphInput(
            content_version=HEAD,
            project_id=PROJECT,
            versions=versions,
            types=core_types(),
            curators=EVERY_KIND_CURATED,
            pinned_items=pinned or {},
            resources=resources,
        ),
        IRIS,
    ).decode()


def test_each_resource_version_is_stated_with_its_kind_but_judged_by_no_process_rule() -> None:
    # Spec: Q08 option 1: a version's kind, item, name and lifecycle, its file digest and its
    # item's module (P5, ontology-relations: `dmwp:fileDigest`, `dmwp:isPartOf`). Not the two
    # marks of the process items the graph describes, which DMW's shapes and a project's own
    # shapes judge (`dmwp:contentDigest`, `dmwp:inModule`): user space keeps its check results.
    resources = seed_resources()
    assert len(resources) >= 3, "the slice holds modules, shapes, questions and examples"
    graph = _graph(resources=resources)
    for resource in resources:
        version = f"<{IRIS.item_version(resource.reference).value}>"
        item = f"<{IRIS.item(resource.reference.item_id).value}>"
        kind_class = f"<{KIND_CLASSES[resource.kind].value}>"
        lines = [line for line in graph.splitlines() if line.startswith(version)]
        assert any(f"#type> {kind_class}" in line for line in lines), resource.kind
        assert any(f"#versionOf> {item}" in line for line in lines), resource.kind
        assert any("schema.org/name>" in line for line in lines), resource.kind
        assert f"{item} <{DMWP.term('lifecycle').value}> " in graph
        assert f'{version} <{DMWP.term("fileDigest").value}> "{resource.file_digest}"' in graph
        assert f"{item} <{DMWP.term('isPartOf').value}> <{IRIS.project(PROJECT).value}>" in graph
        assert not any(f"<{DMWP.term('contentDigest').value}>" in line for line in lines)
        assert f"{item} <{DMWP.term('inModule').value}>" not in graph


def test_a_file_digest_hashes_the_stored_content_without_header_and_name() -> None:
    # Spec: `dmwp:fileDigest` is "the SHA-256 digest of an item version's stored content
    # without its header and name". Expected values are computed here from the stored bytes,
    # not by the writer's code: a JSON item's stored fields but format, item_id and its name,
    # in RFC 8785 form (plain strings and integers, so sorted compact JSON is that form); a
    # derivation rule's SPARQL after its comment header.
    item_id = ItemId.generate()
    asked = CompetencyQuestionContent(
        kind="competency_question",
        question="Who holds the benefice?",
        sparql="SELECT ?who WHERE { ?who a <http://example.org/Person> }",
        example_answer=None,
        expected_result=None,
        tags=(),
    )
    question = serialise_competency_question(item_id, asked)
    remaining = json.loads(question)
    for header in ("format", "item_id", "question"):
        del remaining[header]
    # Not DMW's own JCS writer, which the digest under test uses.
    compact = json.dumps(remaining, sort_keys=True, separators=(",", ":"), ensure_ascii=False)  # noqa: TID251
    sparql = "CONSTRUCT { ?a <http://example.org/b> ?c } WHERE { ?a <http://example.org/d> ?c }"
    rule = serialise_derivation_rule(
        item_id, DerivationRuleContent(kind="derivation_rule", name="Rule", sparql=sparql)
    )
    reference = VersionRef(item_id=item_id, version=GitObjectId("c" * 40))

    stated = described_resource(reference, ProjectItemKind.COMPETENCY_QUESTION, question)
    assert "provenance" not in remaining, "a stored question without provenance stores none"
    assert stated.file_digest == "sha256-jcs:" + hashlib.sha256(compact.encode()).hexdigest()
    rule_digest = described_resource(reference, ProjectItemKind.DERIVATION_RULE, rule).file_digest
    assert rule_digest == "sha256:" + hashlib.sha256(f"{sparql}\n".encode()).hexdigest()


@pytest.mark.asyncio
async def test_pcq5_follows_the_roles_an_older_pinned_step_reads(settings: DmwSettings) -> None:
    # Spec: PG-2: an item version a Workflow pins that no tree holds still gives what its
    # pinners follow; PCQ-5 then names the role the older step reads and no bindings fill.
    reads_role = fictional_library().versions[0]
    older = VersionRef(item_id=reads_role.reference.item_id, version=GitObjectId("e" * 40))
    workflow = new_version(
        WorkflowContent(
            kind="workflow",
            name="Read the guideline",
            description="Reads a fictional guideline by its role.",
            structure=SequenceStructure(kind="sequence"),
            steps=(
                StepUse(
                    key="read",
                    step=str(older),
                    role=WorkflowRole.MAIN,
                    start=StepStart.ON_REQUEST,
                    input_bindings={},
                ),
            ),
            exports={},
            derived_from=None,
        )
    )
    graph = _graph((workflow,), pinned={older: reads_role.content})
    report = await report_on(settings, graph.encode(), questions=("pcq-5",))
    assert result_of(report, "pcq-5").status is CheckStatus.FAILED
    digest = f"<{IRIS.item_version(older).value}> <{DMWP.term('contentDigest').value}>"
    assert digest not in graph, "an older version is followed, not described"
