"""G5 private workspace preferences and inbox queries against disposable Mongo."""

import asyncio
from unittest.mock import AsyncMock
import httpx
import pytest
from fastapi import FastAPI

from datamodel_workflow.core.artifacts import ArtifactRef, SavedArtifactOrigin
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.projects.administration import ProjectConflict
from datamodel_workflow.projects.user_preferences import (
    DocumentPin,
    OntologyPin,
    PipelinePin,
    ThreadPin,
    UserPreferencesService,
    UserWorkspacePreferences,
    UserWorkspacePreferencesPolicy,
    WorkspaceSave,
    WorkspacePane,
)
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.routes.pipeline_views import public_thread
from datamodel_workflow.routes.user_preferences import create_user_preferences_router
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.user_preferences import (
    MongoUserPreferences,
    build_user_preferences_service,
)
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.pipeline import PipelineService, StatusBody
from tests.pipeline.fixtures import SCOPE as PRODUCER_SCOPE
from tests.support.result_grants import RECIPIENT, shared_result
from datamodel_workflow.threads.thread_queries import ThreadListQuery

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
SCOPE = ThreadScope(project_id="project", owner_id="owner")


async def seed(store):
    service = PipelineService(store)
    for identity, owner, intent, recipe, result_types in (
        ("a", "owner", "Alpha [literal]", "recipe-one", ("model",)),
        ("b", "owner", "Bravo", "recipe-two", ("annotations",)),
        ("c", "owner", "Charlie", "recipe-one", ()),
        ("private", "someone-else", "Alpha [literal]", "recipe-one", ("model",)),
    ):
        thread = await service.create(
            identity,
            SCOPE.model_copy(update={"owner_id": owner}),
            branch="main",
            recipe_id=recipe,
            document_ids=("doc",),
            intent=intent,
        )
        await store.append(
            thread,
            StatusBody(status="draft"),
            actor_id=owner,
            changes={
                "result_types": list(result_types),
                "updated_at": "2026-10-03T00:00:00Z",
            },
        )
    # Exact ties prove stable ID fallback rather than insertion order.
    await store.threads.update_many(
        {}, {"$set": {"updated_at": "2026-10-03T00:00:00Z"}}
    )


async def test_literal_search_filters_order_and_cursor_before_limit(disposable_mongo):
    store = PipelineStore(disposable_mongo)
    await seed(store)
    page = await store.list_page(
        SCOPE,
        ThreadListQuery(
            search="[literal]", result_type="model", recipe_id="recipe-one", limit=1
        ),
    )
    assert [entry.thread.thread_id for entry in page.entries] == ["a"]
    assert not (await store.list_page(SCOPE, ThreadListQuery(search=".*"))).entries
    assert [
        entry.thread.thread_id
        for entry in (
            await store.list_page(SCOPE, ThreadListQuery(sort="name"))
        ).entries
    ] == ["a", "b", "c"]
    for sort, order, expected in (
        ("date", (), ["c", "b", "a"]),
        ("name", (), ["a", "b", "c"]),
        ("manual", ("b", "a"), ["b", "a", "c"]),
    ):
        query = ThreadListQuery(sort=sort, manual_order=order, limit=1)
        ids, cursor = [], None
        for _ in range(3):
            page = await store.list_page(SCOPE, query, cursor=cursor)
            ids.extend(entry.thread.thread_id for entry in page.entries)
            cursor = page.next_cursor
        assert ids == expected and cursor is None
    query = ThreadListQuery(sort="name", limit=1)
    cursor = (await store.list_page(SCOPE, query)).next_cursor
    with pytest.raises(InvalidRequest, match="another selection"):
        await store.list_page(
            SCOPE.model_copy(update={"owner_id": "someone-else"}), query, cursor=cursor
        )
    with pytest.raises(ResourceNotFound):
        await store.list_page(SCOPE, query, before="private")


async def test_attention_filter_pages_all_public_input_states_with_search_and_privacy(
    disposable_mongo,
):
    store = PipelineStore(disposable_mongo)
    await seed(store)
    service = PipelineService(store)
    for identity, owner, status, outcome, intent in (
        ("review", "owner", "paused", None, "Alpha [literal]"),
        ("invalid", "owner", "invalid", None, "Alpha [literal]"),
        ("changes", "owner", "complete", "changes_requested", "Alpha [literal]"),
        ("running", "owner", "running", None, "Alpha [literal]"),
        ("accepted", "owner", "complete", "accepted", "Alpha [literal]"),
        ("completed", "owner", "complete", "completed", "Alpha [literal]"),
        ("foreign-review", "someone-else", "paused", None, "Alpha [literal]"),
    ):
        thread = await service.create(
            identity,
            SCOPE.model_copy(update={"owner_id": owner}),
            branch="main",
            recipe_id="recipe-one",
            document_ids=("doc",),
            intent=intent,
        )
        await store.append(
            thread,
            StatusBody(status=status),
            actor_id=owner,
            changes={
                "status": status,
                "terminal_outcome": outcome,
                "updated_at": "2026-10-03T00:00:00Z",
            },
        )
    preferences = UserWorkspacePreferences(read_revisions={"changes": 1})
    query = ThreadListQuery(
        status="needs_attention",
        search="[literal]",
        sort="manual",
        manual_order=("running", "review", "changes", "invalid", "a"),
        limit=1,
    )
    identities, cursor = [], None
    while True:
        page = await store.list_page(
            SCOPE, query, preferences=preferences, cursor=cursor
        )
        identities.extend(entry.thread.thread_id for entry in page.entries)
        assert all(entry.unread for entry in page.entries)
        assert all(
            public_thread(entry.thread).status in {"needs_review", "needs_input"}
            for entry in page.entries
        )
        cursor = page.next_cursor
        if cursor is None:
            break
    assert identities == ["review", "changes", "invalid", "a"]
    input_page = await store.list_page(
        SCOPE, query.model_copy(update={"status": "needs_input", "limit": 50})
    )
    assert [entry.thread.thread_id for entry in input_page.entries] == [
        "changes",
        "invalid",
        "a",
    ]
    first = await store.list_page(SCOPE, query)
    with pytest.raises(InvalidRequest) as failure:
        await store.list_page(
            SCOPE,
            query.model_copy(update={"status": "needs_review"}),
            cursor=first.next_cursor,
        )
    assert failure.value.code == "thread.cursor_selection"


async def test_concurrent_preferences_have_one_winner_and_replays_preserve_it(
    disposable_mongo,
):
    store = PipelineStore(disposable_mongo)
    await seed(store)
    policy = UserWorkspacePreferencesPolicy(operation_history_limit=2)
    barrier = asyncio.Barrier(2)

    async def observed(scope, identities):
        await barrier.wait()
        return await store.thread_revisions(scope, identities)

    service = UserPreferencesService(
        MongoUserPreferences(disposable_mongo, policy),
        observed,
        policy,
        check_result=AsyncMock(),
    )
    commands = [
        WorkspaceSave(
            expected_revision=0,
            operation_id=operation,
            preferences=UserWorkspacePreferences(
                thread_order=order,
                read_revisions={"a": 1},
                left=WorkspacePane(
                    view="document",
                    pin=DocumentPin(
                        corpus_id="fictional-notebook",
                        document_id="literal/id",
                        source_revision="v1",
                    ),
                ),
                right=WorkspacePane(
                    view="pipeline",
                    pin=PipelinePin(
                        recipe_id="recipe-one",
                        thread_id="a",
                        run_id=f"historical-{operation}",
                    ),
                ),
            ),
        )
        for operation, order in (("first", ("a", "b")), ("second", ("b", "a")))
    ]
    outcomes = await asyncio.gather(
        *(service.save(SCOPE, command) for command in commands), return_exceptions=True
    )
    assert sum(isinstance(value, ProjectConflict) for value in outcomes) == 1
    winner = next(value for value in outcomes if not isinstance(value, Exception))
    assert winner.revision == 1
    assert (await service.read(SCOPE)).preferences == winner.preferences
    service.thread_revisions = store.thread_revisions
    command = commands[outcomes.index(winner)]
    assert await service.save(SCOPE, command) == winner
    with pytest.raises(ProjectConflict) as changed:
        await service.save(
            SCOPE,
            command.model_copy(update={"preferences": UserWorkspacePreferences()}),
        )
    assert changed.value.code == "preferences.operation_conflict"
    assert await disposable_mongo["user_workspace_preferences"].count_documents({}) == 1
    other = await service.read(SCOPE.model_copy(update={"owner_id": "someone-else"}))
    assert other.revision == 0 and other.preferences.thread_order == ()
    for revision in (1, 2):
        await service.save(
            SCOPE,
            WorkspaceSave(
                expected_revision=revision,
                operation_id=f"later-{revision}",
                preferences=winner.preferences,
            ),
        )
    with pytest.raises(ProjectConflict) as evicted:
        await service.save(SCOPE, command)
    assert evicted.value.code == "preferences.revision_conflict"
    assert (await service.read(SCOPE)).revision == 3
    aggregate = await service.store.read(SCOPE)
    assert len(aggregate.operations) == policy.operation_history_limit


@pytest.mark.parametrize("producer", ["private", "foreign-project"])
@pytest.mark.parametrize("view", ["thread", "ontology", "pipeline"])
async def test_exact_result_pin_checks_origin_scope_even_with_an_owned_thread(
    disposable_mongo,
    producer,
    view,
):
    store = PipelineStore(disposable_mongo)
    await seed(store)
    await PipelineService(store).create(
        "foreign-project",
        SCOPE.model_copy(update={"project_id": "foreign"}),
        branch="main",
        recipe_id="recipe-one",
        document_ids=("doc",),
        intent="Foreign project scope fixture",
    )

    async def check_result(reference, scope):
        await store.thread_revisions(scope, (reference.origin.thread_id,))

    service = UserPreferencesService(
        MongoUserPreferences(disposable_mongo, UserWorkspacePreferencesPolicy()),
        store.thread_revisions,
        check_result=check_result,
    )
    reference = ArtifactRef(
        producer_id="annotate",
        kind="model" if view == "ontology" else "annotations",
        sha256="a" * 64,
        origin=SavedArtifactOrigin(
            thread_id=producer,
            attempt_id="old-run",
            item_id="old-checkpoint",
            stage_id="annotate",
            sha256="a" * 64,
        ),
    )

    def pane(result):
        return WorkspacePane(
            view=view,
            pin=OntologyPin(
                result_reference=result, release_sha256="b" * 64, term_iri="urn:term"
            )
            if view == "ontology"
            else PipelinePin(thread_id="a", result_reference=result)
            if view == "pipeline"
            else ThreadPin(thread_id="a", result_reference=result),
        )

    command = WorkspaceSave(
        expected_revision=0,
        operation_id="pin-exact",
        preferences=UserWorkspacePreferences(left=pane(reference)),
    )
    with pytest.raises(ResourceNotFound, match="private thread"):
        await service.save(SCOPE, command)
    assert (await service.read(SCOPE)).revision == 0
    assert await disposable_mongo["user_workspace_preferences"].count_documents({}) == 0
    allowed = reference.model_copy(
        update={"origin": reference.origin.model_copy(update={"thread_id": "b"})}
    )
    command = command.model_copy(
        update={"preferences": UserWorkspacePreferences(left=pane(allowed))}
    )
    saved = await service.save(SCOPE, command)
    assert saved.preferences.left.pin.result_reference == allowed
    assert await service.save(SCOPE, command) == saved
    assert (await service.read(SCOPE)) == saved
    with pytest.raises(ProjectConflict) as failure:
        await service.save(SCOPE, command.model_copy(update={"operation_id": "stale"}))
    assert failure.value.code == "preferences.revision_conflict"


@pytest.mark.parametrize("view", ["thread", "pipeline"])
async def test_granted_result_pins_validate_exact_authority_without_private_history(
    disposable_mongo, view
):
    results, grants, grant, _frozen, _thread, _seen, denied = await shared_result(
        database=disposable_mongo
    )
    service = build_user_preferences_service(
        ApplicationSettings(project={"project_id": "project"}),
        disposable_mongo,
        results.store.thread_revisions,
        results,
    )
    pin = (
        PipelinePin(result_reference=grant.reference)
        if view == "pipeline"
        else ThreadPin(result_reference=grant.reference)
    )
    command = WorkspaceSave(
        expected_revision=0,
        operation_id="shared-pin",
        preferences=UserWorkspacePreferences(left=WorkspacePane(view=view, pin=pin)),
    )
    with pytest.raises(ResourceNotFound) as failure:
        await service.save(RECIPIENT, command)
    assert failure.value.code == "pipeline.grant_unavailable"
    await results.grant_result(grant, PRODUCER_SCOPE)
    saved = await service.save(RECIPIENT, command)
    assert saved.preferences.left.pin.result_reference == grant.reference
    assert saved.preferences.direct_threads() == ()
    assert (await service.read(RECIPIENT)).preferences == saved.preferences
    with pytest.raises(ResourceNotFound):
        await results.store.get(grant.reference.origin.thread_id, RECIPIENT)
    with pytest.raises(ResourceNotFound):
        await service.save(
            RECIPIENT,
            command.model_copy(
                update={
                    "expected_revision": saved.revision,
                    "operation_id": "private-browse",
                    "preferences": command.preferences.model_copy(
                        update={"thread_order": (grant.reference.origin.thread_id,)}
                    ),
                }
            ),
        )
    retry = command.model_copy(
        update={"expected_revision": saved.revision, "operation_id": "recheck-pin"}
    )
    denied.add(RECIPIENT.owner_id)
    with pytest.raises(InvalidRequest) as failure:
        await service.save(RECIPIENT, retry)
    assert failure.value.code == "corpus_read_denied"
    denied.clear()
    await grants.revoke(grant.grant_id, PRODUCER_SCOPE)
    with pytest.raises(ResourceNotFound) as failure:
        await service.save(RECIPIENT, retry)
    assert failure.value.code == "pipeline.grant_unavailable"
    assert (await service.read(RECIPIENT)).revision == saved.revision


async def test_mounted_preferences_and_unread_never_mark_newer_changes_read(
    disposable_mongo,
):
    store = PipelineStore(disposable_mongo)
    await seed(store)
    settings = ApplicationSettings(project={"project_id": "project"})
    runtime = PipelineRuntime(store, settings, REGISTRY)
    preferences = build_user_preferences_service(
        settings, disposable_mongo, store.thread_revisions, runtime.results
    )
    identity = {"_id": "owner"}

    async def service():
        return runtime

    async def preferences_service():
        return preferences

    async def branch(_name):
        pass

    app = FastAPI()
    app.include_router(
        create_thread_router(
            project_id="project", service_factory=service, check_branch=branch
        )
    )
    app.include_router(
        create_user_preferences_router(
            project_id="project", service_factory=preferences_service
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: identity
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test"
    ) as http:
        initial = await http.get("/api/threads", params={"sort": "name", "limit": 1})
        assert initial.status_code == 200, initial.text
        assert initial.json()[0]["unread"] is True
        assert initial.headers["X-Next-Cursor"]
        assert (await http.get("/api/projects/other/preferences")).status_code == 404
        assert "/api/projects/{project_id}/preferences" in app.openapi()["paths"]
        assert not any(
            parameter["name"] == "task"
            for parameter in app.openapi()["paths"]["/api/threads"]["get"]["parameters"]
        )
        body = {
            "expected_revision": 0,
            "operation_id": "read-one",
            "preferences": {
                "thread_order": ["b", "a"],
                "read_revisions": {"a": 1},
                "thread_sort": "manual",
                "left": {"view": "thread", "pin": {"view": "thread", "thread_id": "a"}},
                "right": {"view": "document"},
            },
        }
        saved = await http.put("/api/projects/project/preferences", json=body)
        assert saved.status_code == 200, saved.text
        assert (
            await http.put("/api/projects/project/preferences", json=body)
        ).json() == saved.json()
        page = await http.get("/api/threads", params={"limit": 1})
        assert page.json()[0]["_id"] == "b"
        a = (await http.get("/api/threads", params={"search": "Alpha"})).json()[0]
        assert a["read_revision"] == 1 and a["revision"] == 2 and a["unread"] is True
        read_current = {
            **body,
            "expected_revision": 1,
            "operation_id": "read-current",
            "preferences": {**body["preferences"], "read_revisions": {"a": 2}},
        }
        assert (
            await http.put("/api/projects/project/preferences", json=read_current)
        ).status_code == 200
        assert (await http.get("/api/threads", params={"search": "Alpha"})).json()[0][
            "unread"
        ] is False
        thread = await store.get("a", SCOPE)
        await store.append(thread, StatusBody(status="draft"), actor_id="owner")
        assert (await http.get("/api/threads", params={"search": "Alpha"})).json()[0][
            "unread"
        ] is True
        assert (
            await http.put("/api/projects/project/preferences", json=read_current)
        ).json()["revision"] == 2
        future = {
            **read_current,
            "expected_revision": 2,
            "operation_id": "future",
            "preferences": {"read_revisions": {"a": 4}},
        }
        failure = await http.put("/api/projects/project/preferences", json=future)
        assert (
            failure.status_code == 422
            and failure.json()["detail"]["code"] == "preferences.future_read_revision"
        )
        identity["_id"] = "someone-else"
        assert (await http.get("/api/projects/project/preferences")).json()[
            "revision"
        ] == 0
        assert [row["_id"] for row in (await http.get("/api/threads")).json()] == [
            "private"
        ]
        leaked = await http.put("/api/projects/project/preferences", json=body)
        assert leaked.status_code == 404


async def test_existing_preference_revision_cas_replays_a_concurrent_operation(
    disposable_mongo,
):
    store = PipelineStore(disposable_mongo)
    await seed(store)
    policy = UserWorkspacePreferencesPolicy()
    service = UserPreferencesService(
        MongoUserPreferences(disposable_mongo, policy),
        store.thread_revisions,
        policy,
        check_result=AsyncMock(),
    )
    await service.save(
        SCOPE,
        WorkspaceSave(
            expected_revision=0,
            operation_id="initial",
            preferences=UserWorkspacePreferences(),
        ),
    )
    barrier = asyncio.Barrier(2)

    async def observed(scope, identities):
        await barrier.wait()
        return await store.thread_revisions(scope, identities)

    service.thread_revisions = observed
    command = WorkspaceSave(
        expected_revision=1,
        operation_id="same-update",
        preferences=UserWorkspacePreferences(
            thread_order=("b", "a"), read_revisions={"a": 1}
        ),
    )
    first, replay = await asyncio.gather(
        service.save(SCOPE, command), service.save(SCOPE, command)
    )
    assert first == replay and first.revision == 2
    assert (await service.read(SCOPE)) == first
    assert await disposable_mongo["user_workspace_preferences"].count_documents({}) == 1
