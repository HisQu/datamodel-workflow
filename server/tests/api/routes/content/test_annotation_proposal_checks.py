"""LRG-1: an engine-generated annotation artifact passes the library's process shapes."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.process_graph import ProcessGraphInput, process_graph
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_VOCABULARY_VERSION
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import ProjectItemKind
from dmw.data import build_check_engine
from dmw.kernel.checks import CheckRequest, CheckStatus, InferenceMode, RdfGraphSource, ShapesCheck
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.api.routes.content.test_content_annotation_routes import api_world
from tests.api.routes.data.knowledge_world import annotated as _annotated
from tests.content.conftest import settings_for

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

__all__ = ["api_world"]
pytestmark = pytest.mark.mongo_integration
SHAPES = Path(__file__).resolve().parents[4] / "seed/library/items/shapes/dmw-process-shapes.ttl"


def test_generated_annotation_proposal_passes_process_shapes(
    api_world: ApiWorld, tmp_path: Path
) -> None:
    world = api_world
    _annotated(world)
    proposals = world.client.get(
        f"/api/projects/{world.project_id}/content/change-sets", headers=world.headers
    ).json()
    proposal = next(p for p in proposals if p["title"] == "Annotations of 1/1, from step annotate")
    view = world.client.get(
        f"/api/content/change-sets/{proposal['change_set_id']}", headers=world.headers
    ).json()
    reference = next(item["new"] for item in view["items"] if item["kind"] == "artifact")
    definition = world.client.get(f"/api/content/items/{reference}", headers=world.headers).json()[
        "definition"
    ]
    artifact = ArtifactContent.model_validate(definition)
    graph = process_graph(
        ProcessGraphInput(
            content_version=CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40)),
            project_id=ProjectId.parse(world.project_id),
            versions=(ProcessItemVersion(VersionRef.parse(reference), artifact),),
            types=core_types(),
            curators={ProjectItemKind.ARTIFACT: frozenset({UserId.generate()})},
        ),
        InstanceIris("https://example.invalid/id"),
    )
    asyncio.run(_check(graph, tmp_path))


async def _check(graph: bytes, tmp_path: Path) -> None:
    engine = build_check_engine(settings_for(tmp_path).data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(PROCESS_VOCABULARY_VERSION, DMWP.turtle),),
                data=(RdfGraphSource("generated proposal", graph),),
                shapes_checks=(
                    ShapesCheck(
                        "process shapes",
                        RdfGraphSource("library", SHAPES.read_bytes()),
                        InferenceMode.NONE,
                    ),
                ),
                competency_question_checks=(),
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()
    (result,) = report.results
    assert result.status is CheckStatus.PASSED, result.findings
