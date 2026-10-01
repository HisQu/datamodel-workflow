"""Human RDF corrections use the frozen model attempt and immutable thread history."""

from __future__ import annotations

import pytest

from tests.support.modelling_actions import saved_model_draft, saved_search_model_draft

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def edit_body(current: dict, content: dict, *, tbox: str) -> dict:
    model = content["stages"][-1]["proposal"]
    return {
        "expected_revision": current["revision"],
        "draft_item_id": current["current_draft"]["item_id"],
        "draft_revision": current["current_draft"]["revision"],
        "tbox": tbox,
        "abox": model["abox"],
        "shapes": model["shapes"],
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_terminal_model_edit_rechecks_and_requires_fresh_owner_review(
    model_http,
) -> None:
    client, service, database, state = model_http
    current, _ = await saved_model_draft(client, service, state, "human-model")
    original = await database.thread_items.find_one(
        {
            "thread_id": "human-model",
            "item_id": current["current_draft"]["item_id"],
        }
    )
    assert original is not None
    content = (await service.repository.decode_item(original)).body.content.model_dump(
        mode="json", exclude_unset=True
    )
    tbox = content["stages"][-1]["proposal"]["tbox"]
    changed = tbox + (
        "\n<https://example.org/own#Petition> "
        '<http://www.w3.org/2000/01/rdf-schema#comment> "human correction" .\n'
    )
    body = edit_body(current, content, tbox=changed)
    endpoint = "/api/threads/human-model/model-draft"
    assert (
        await client.put(endpoint, json=body, headers={"x-test-owner": "bob"})
    ).status_code == 404
    assert (
        await client.put(endpoint, json={**body, "expected_revision": 1})
    ).status_code == 409
    excluded = state["sources"]["s1"].document
    state["excluded_sources"] = {excluded}
    assert (await client.put(endpoint, json=body)).status_code == 403
    state["excluded_sources"] = set()

    saved = await client.put(endpoint, json=body)
    assert saved.status_code == 200, saved.text
    revised = saved.json()
    assert revised["status"] == "needs_review"
    assert revised["current_draft"]["revision"] == 2
    assert revised["current_draft"]["item_id"] != body["draft_item_id"]
    revised_item = await database.thread_items.find_one(
        {
            "thread_id": "human-model",
            "item_id": revised["current_draft"]["item_id"],
        }
    )
    assert revised_item is not None
    edited = (
        await service.repository.decode_item(revised_item)
    ).body.content.model_dump(mode="json", exclude_unset=True)
    assert edited["report"]["valid"] is True
    assert edited["stages"][-1]["proposal"]["tbox"] == changed
    assert (
        "human correction"
        in edited["stages"][-1]["candidate"]["tbox_patch"]["additions_nt"]
    )
    assert edited["input_sha256"] == content["input_sha256"]
    assert edited["prompt_sha256"] == content["prompt_sha256"]
    assert edited["stages"][-1]["transcript"] == content["stages"][-1]["transcript"]
    assert (
        edited["stages"][-1]["usage_by_call"] == content["stages"][-1]["usage_by_call"]
    )
    audit = revised_item["body"]["human_model_edit"]
    assert audit["parent_draft_item_id"] == body["draft_item_id"]
    assert audit["editor_id"] == "alice" and audit["changed_fields"] == ["tbox"]
    assert len(audit["evidence_documents"]) == 2
    assert await database.thread_items.find_one({"_id": original["_id"]}) == original
    assert len(state["calls"]) == 1
    assert (
        await client.post(
            "/api/threads/human-model/review",
            json={
                "expected_revision": revised["revision"],
                "draft_item_id": body["draft_item_id"],
                "draft_revision": 1,
                "decision": "reviewed",
            },
        )
    ).status_code == 409
    review = await client.post(
        "/api/threads/human-model/review",
        json={
            "expected_revision": revised["revision"],
            "draft_item_id": revised["current_draft"]["item_id"],
            "draft_revision": 2,
            "decision": "reviewed",
        },
    )
    assert review.status_code == 200, review.text
    assert review.json()["status"] == "accepted"
    assert (
        await client.put(
            endpoint,
            json={
                **body,
                "expected_revision": review.json()["revision"],
                "draft_item_id": revised["current_draft"]["item_id"],
                "draft_revision": 2,
            },
        )
    ).status_code == 409


@pytest.mark.integration
@pytest.mark.asyncio
async def test_invalid_rdf_is_saved_as_unreviewable_revision_then_correctable(
    model_http,
) -> None:
    client, service, database, state = model_http
    current, _ = await saved_model_draft(client, service, state, "human-invalid")
    original = await database.thread_items.find_one(
        {
            "thread_id": "human-invalid",
            "item_id": current["current_draft"]["item_id"],
        }
    )
    assert original is not None
    content = (await service.repository.decode_item(original)).body.content.model_dump(
        mode="json", exclude_unset=True
    )
    endpoint = "/api/threads/human-invalid/model-draft"
    broken = await client.put(
        endpoint, json=edit_body(current, content, tbox="not Turtle")
    )
    assert broken.status_code == 200, broken.text
    invalid = broken.json()
    assert invalid["status"] == "needs_input"
    invalid_item = await database.thread_items.find_one(
        {
            "thread_id": "human-invalid",
            "item_id": invalid["current_draft"]["item_id"],
        }
    )
    assert invalid_item is not None
    assert (await service.repository.decode_item(invalid_item)).body.content.model_dump(
        mode="json", exclude_unset=True
    )["report"]["valid"] is False
    assert (
        await client.post(
            "/api/threads/human-invalid/review",
            json={
                "expected_revision": invalid["revision"],
                "draft_item_id": invalid["current_draft"]["item_id"],
                "draft_revision": 2,
                "decision": "reviewed",
            },
        )
    ).status_code == 409
    assert (
        await client.put(
            endpoint,
            json=edit_body(
                current, content, tbox=content["stages"][-1]["proposal"]["tbox"]
            ),
        )
    ).status_code == 409
    repaired = await client.put(
        endpoint,
        json=edit_body(
            invalid,
            (
                await service.repository.decode_item(invalid_item)
            ).body.content.model_dump(mode="json", exclude_unset=True),
            tbox=content["stages"][-1]["proposal"]["tbox"],
        ),
    )
    assert repaired.status_code == 200, repaired.text
    assert repaired.json()["status"] == "needs_review"
    assert repaired.json()["current_draft"]["revision"] == 3
    assert len(state["calls"]) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_discovery_is_rechecked_and_frozen_into_human_edit(
    model_http,
) -> None:
    client, service, database, state = model_http
    current, source, discovered = await saved_search_model_draft(
        client,
        service,
        database,
        state,
        "human-search",
    )
    item = await database.thread_items.find_one(
        {
            "thread_id": "human-search",
            "item_id": source["item_id"],
        }
    )
    assert item is not None
    content = (await service.repository.decode_item(item)).body.content.model_dump(
        mode="json", exclude_unset=True
    )
    tbox = content["stages"][-1]["proposal"]["tbox"]
    changed = tbox + (
        "\n<https://example.org/own#Petition> "
        '<http://www.w3.org/2000/01/rdf-schema#comment> "human evidence" .\n'
    )
    body = edit_body(current, content, tbox=changed)
    endpoint = "/api/threads/human-search/model-draft"
    state["excluded_sources"] = {discovered.document}
    assert (await client.put(endpoint, json=body)).status_code == 403
    state["excluded_sources"] = set()
    saved = await client.put(endpoint, json=body)
    assert saved.status_code == 200, saved.text
    revised = saved.json()
    revised_item = await database.thread_items.find_one(
        {
            "thread_id": "human-search",
            "item_id": revised["current_draft"]["item_id"],
        }
    )
    assert revised_item is not None
    refs = revised_item["body"]["human_model_edit"]["evidence_documents"]
    assert discovered.document.model_dump(mode="json") in refs
    assert (await service.repository.decode_item(revised_item)).body.content.model_dump(
        mode="json", exclude_unset=True
    )["report"]["valid"] is True
