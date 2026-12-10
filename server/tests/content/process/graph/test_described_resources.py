"""The process graph describes every versioned resource of a process, not only its definitions
(audit Q08), and follows what an older pinned version reads (process-governance.md PG-2).
Seed and fictional items only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import KIND_CLASSES
from dmw.content.process.graph.process_graph import ProcessGraphInput, process_graph
from dmw.content.process.graph.resource_triples import (
    RESOURCE_KINDS,
    DescribedResource,
    described_resource,
)
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.workflows import (
    SequenceStructure,
    StepStart,
    StepUse,
    WorkflowContent,
    WorkflowRole,
)
from dmw.kernel.checks import CheckStatus
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.content.process.graph.process_graph_inputs import fictional_library
from tests.content.process.graph.process_shape_cases import (
    EVERY_KIND_CURATED,
    HEAD,
    IRIS,
    PROJECT,
    new_version,
    report_on,
    result_of,
)
from tests.seed.seed_files import seed_items

if TYPE_CHECKING:
    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.config import DmwSettings
    from tests.seed.seed_files import SeedItem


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


def _seed_resources() -> tuple[DescribedResource, ...]:
    """One of each resource kind the seed slice holds, read from its stored file."""
    first: dict[ProjectItemKind, SeedItem] = {}
    for item in seed_items():
        if item.kind in RESOURCE_KINDS:
            first.setdefault(item.kind, item)
    return tuple(
        described_resource(item.version.reference, item.kind, item.path.read_bytes())
        for item in first.values()
    )


def test_each_resource_version_is_described_as_its_kind_in_its_module() -> None:
    # Spec: Q08 option 1: identity, version, module, lifecycle and digest, as a process item's.
    resources = _seed_resources()
    assert len(resources) >= 3, "the slice holds modules, shapes, questions and examples"
    graph = _graph(resources=resources)
    module = IRIS.project(PROJECT).value
    for resource in resources:
        version = f"<{IRIS.item_version(resource.reference).value}>"
        item = f"<{IRIS.item(resource.reference.item_id).value}>"
        kind_class = f"<{KIND_CLASSES[resource.kind].value}>"
        lines = [line for line in graph.splitlines() if line.startswith(version)]
        assert any(f"#type> {kind_class}" in line for line in lines), resource.kind
        assert any(f"#versionOf> {item}" in line for line in lines), resource.kind
        assert any("#contentDigest>" in line for line in lines), resource.kind
        assert any("schema.org/name>" in line for line in lines), resource.kind
        assert f"{item} <https://w3id.org/hisqu/dmw/process#inModule> <{module}>" in graph
        assert f"{item} <https://w3id.org/hisqu/dmw/process#lifecycle> " in graph


def test_equal_content_under_another_name_has_the_same_digest() -> None:
    # Spec: PS-10 finds exact copies by digest; the name is no part of the content.
    example = next(item for item in seed_items() if item.kind.value == "few_shot_example")
    content = example.path.read_bytes()
    renamed = content.replace(b'"name": "', b'"name": "Copy of ', 1)
    assert renamed != content
    one = described_resource(example.version.reference, example.kind, content)
    other = described_resource(example.version.reference, example.kind, renamed)
    assert one.name != other.name
    assert one.digest == other.digest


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
