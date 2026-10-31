"""The process check reasons first (F72): the seed's process graph, through the real request
builder and check engine, is checked for consistency on its closure before any shape or
question. Fictional seed only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.ontology_core import PACKAGED_CORE
from dmw.content.process.graph.process_graph import (
    ProcessGraphInput,
    change_context,
    process_graph,
)
from dmw.content.project.check_requests import GraphChecks, process_check_request
from dmw.data import build_check_engine
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    CheckStatus,
    RdfGraphSource,
)
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from tests.seed.seed_files import seed_items

MODEL = (RdfGraphSource(PACKAGED_CORE.reference, PACKAGED_CORE.vocabulary.turtle),)
"""The shipped DMW process ontology, as the closure gives it today (AR-04)."""

if TYPE_CHECKING:
    from dmw.kernel.config import DmwSettings


@pytest.mark.asyncio
async def test_a_process_check_reasons_and_checks_consistency_first(
    settings: DmwSettings,
) -> None:
    iris = InstanceIris("http://dmw.test/id")
    head = CollectionVersionRef(collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40))
    curator = UserId.generate()
    graph = process_graph(
        ProcessGraphInput(
            content_version=head,
            project_id=ProjectId.generate(),
            versions=tuple(
                item.version
                for item in seed_items()
                if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
            ),
            types=core_types(),
            curators={kind: frozenset({curator}) for kind in PROCESS_ITEM_KINDS},
        ),
        iris,
    )
    no_checks = GraphChecks(shapes_checks=(), competency_question_checks=())
    engine = build_check_engine(settings.data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            process_check_request(no_checks, MODEL, graph, change_context({}, head, iris))
        )
    finally:
        await engine.stop()

    assert [(result.check_id, result.status) for result in report.results] == [
        (CONSISTENCY_CHECK_ID, CheckStatus.PASSED),
        (UNSATISFIABLE_CLASSES_CHECK_ID, CheckStatus.PASSED),
    ]
    assert report.inferred_triple_count is not None
