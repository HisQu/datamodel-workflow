"""Unsupported edits fail closed against the witnessed release."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.data import DatasetId
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.rdf_vocabularies import RDFS
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.companion_admissions.support import (
    EDITOR,
    EX,
    TARGET,
    capture,
    instance_facts,
    published,
    replace_value,
)

if TYPE_CHECKING:
    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.mark.parametrize(
    ("operation", "reason"),
    [
        ("addition", "needs_evidence"),
        ("outside", "outside_form_graph"),
        ("load", "unsupported_operation"),
        ("service", "unsupported_operation"),
        ("clear", "unsupported_operation"),
        ("blank", "blank_node"),
        ("mixed", "mixed_edit"),
        ("unchanged", "no_change"),
        ("new_entity", "unsupported_new_entity"),
    ],
)
async def test_refused_capture_is_not_recorded(
    knowledge: KnowledgeData, operation: str, reason: str
) -> None:
    version = await published(knowledge)
    marker = knowledge.iris.dataset_version(DatasetId.parse(version.release.dataset_id), 1).value
    root = instance_facts().source
    entity = knowledge.iris.extracted_entity(root.thread_id, root.entry_number, "ada").value
    updates = {
        "addition": (
            f"INSERT DATA {{ GRAPH <{marker}> {{ <{entity}> "
            f'<{RDFS["comment"].value}> "new evidence needed" . }} }}'
        ),
        "outside": 'INSERT DATA { GRAPH <urn:fictional:other> { <urn:s> <urn:p> "other" . } }',
        "load": "LOAD <https://fictional.invalid/never-fetch>",
        "service": (
            f"INSERT {{ GRAPH <{marker}> {{ <urn:s> <urn:p> ?o }} }} "
            "WHERE { SERVICE <https://fictional.invalid/never-fetch> { ?s ?p ?o } }"
        ),
        "clear": f"CLEAR GRAPH <{marker}>",
        "blank": f'INSERT DATA {{ GRAPH <{marker}> {{ [] <urn:p> "blank" . }} }}',
        "mixed": replace_value(marker, entity, RDFS["label"].value, '"Ada"@en', '"A"@en')
        + ";"
        + replace_value(marker, f"{EX}Person", RDFS["label"].value, '"Person"@en', '"Human"@en'),
        "unchanged": f'DELETE DATA {{ GRAPH <{marker}> {{ <{entity}> <urn:p> "absent" . }} }}',
        "new_entity": replace_value(
            marker,
            entity,
            f"{EX}livesIn",
            f"<{knowledge.iris.extracted_entity(root.thread_id, root.entry_number, 'town').value}>",
            f"<{knowledge.iris.extracted_entity(root.thread_id, root.entry_number, 'new').value}>",
        ),
    }
    edit = capture(marker, updates[operation])
    with pytest.raises(DmwError) as refused:
        await knowledge.connected_apps.admit(
            edit, app_id="fictional-rs", target_id=TARGET, actor_user_id=EDITOR, now=fictional.AT
        )
    assert refused.value.code is ErrorCode.COMPANION_EDIT_UNSUPPORTED
    assert refused.value.details["reason"] == reason
    assert await knowledge.connected_apps.pending_deliveries() == ()


@pytest.mark.parametrize(
    "marker",
    [
        "https://unknown.invalid/publication",
        "http://dmw.invalid/id/datasets/unknown",
        "urn:fictional:unknown",
    ],
)
async def test_unknown_marker_is_not_a_publication(knowledge: KnowledgeData, marker: str) -> None:
    with pytest.raises(DmwError) as refused:
        await knowledge.connected_apps.publication_of(marker)
    assert refused.value.code is ErrorCode.COMPANION_PUBLICATION_UNKNOWN
    with pytest.raises(DmwError) as admission_refused:
        await knowledge.connected_apps.admit(
            capture(marker, "INSERT DATA {}"),
            app_id="fictional-rs",
            target_id=TARGET,
            actor_user_id=EDITOR,
            now=fictional.AT,
        )
    assert admission_refused.value.code is ErrorCode.COMPANION_PUBLICATION_UNKNOWN


async def test_publication_membership_read_and_export_receipt_target_are_exact(
    knowledge: KnowledgeData,
) -> None:
    version = await published(knowledge)
    dataset_id = DatasetId.parse(version.release.dataset_id)
    marker = knowledge.iris.dataset_version(dataset_id, 1).value
    project, dataset, number = await knowledge.connected_apps.publication_of(marker)
    assert str(project) == fictional.PROJECT
    assert dataset == dataset_id
    assert number == 1
    with pytest.raises(DmwError) as refused:
        await knowledge.connected_apps.admit(
            capture(marker, "INSERT DATA {}"),
            app_id="fictional-rs",
            target_id="other-target",
            actor_user_id=EDITOR,
            now=fictional.AT,
        )
    assert refused.value.code is ErrorCode.COMPANION_PUBLICATION_UNKNOWN
