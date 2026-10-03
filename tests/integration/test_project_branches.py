"""Scoped canonical registry CAS and real local Git, using disposable Mongo only."""

import asyncio
from datetime import UTC, datetime

import pytest

from datamodel_workflow.core.errors import StateConflict
from datamodel_workflow.datamodel.sources.branches import (
    BranchRegistration,
    BranchReservation,
    CreateProjectBranch,
    ImportProjectBranch,
    branch_request_sha256,
)
from datamodel_workflow.runtime.demo_sources.git import (
    LocalGitPublisher,
    initialize_demo_repository,
)
from datamodel_workflow.runtime.project_branches import (
    MongoProjectBranchRegistry,
    ProjectBranches,
)
from datamodel_workflow.runtime.settings.deployment import load_database_settings
from tests.support.project_settings import service

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
REPOSITORY = "HisQu/test"


def reservation(project="rg", operation="register", name="Main", repository=REPOSITORY):
    command = ImportProjectBranch(
        branch_id="main", name=name, expected_head_sha="a" * 40, operation_id=operation
    )
    return BranchReservation(
        registration=BranchRegistration(
            project_id=project,
            repository=repository,
            branch_id="main",
            name=name,
            registered_head_sha="a" * 40,
            operation_id=operation,
            actor_id="root",
            action="import",
            created_at=datetime.now(UTC),
        ),
        request_sha256=branch_request_sha256(project, repository, "root", command),
        status="pending",
    )


async def test_reservation_unique_identity_replay_scope_and_no_read_writes(
    disposable_mongo,
):
    settings = load_database_settings(
        environ={"PROJECT_BRANCHES_COLLECTION": "custom_project_branches"}
    )
    store = MongoProjectBranchRegistry(
        disposable_mongo, collection=settings.project_branches_collection
    )
    assert await store.list("rg", REPOSITORY, "", 50) == ()
    assert (
        "custom_project_branches" not in await disposable_mongo.list_collection_names()
    )
    first, second = await asyncio.gather(
        *(store.reserve(reservation()) for _ in range(2))
    )
    assert first == second
    assert await store.collection.count_documents({}) == 1
    with pytest.raises(StateConflict):
        await store.reserve(reservation(name="Changed"))
    with pytest.raises(StateConflict):
        await store.reserve(reservation(operation="new-op"))
    await asyncio.gather(*(store.activate(first) for _ in range(2)))
    assert (
        await store.get("rg", REPOSITORY, "main")
    ).registration == first.registration
    foreign = await store.reserve(reservation(project="foreign"))
    await store.activate(foreign)
    assert len(await store.list("rg", REPOSITORY, "", 50)) == 1
    assert await store.get("rg", "HisQu/foreign", "main") is None
    assert await store.operation("other", "register") is None
    assert "ontology_branches" not in await disposable_mongo.list_collection_names()


async def test_real_git_effect_mongo_activation_recovery_and_concurrent_creation(
    disposable_mongo, tmp_path
):
    initial = initialize_demo_repository(
        tmp_path, {"core.ttl": b"Frozen"}, repository=REPOSITORY
    )
    git = LocalGitPublisher(tmp_path, REPOSITORY)
    store = MongoProjectBranchRegistry(
        disposable_mongo,
        collection=load_database_settings(environ={}).project_branches_collection,
    )
    backend = ProjectBranches(store, service(), repository=REPOSITORY, git=git)
    await backend.register(
        "rg",
        "root",
        ImportProjectBranch(
            branch_id="main",
            name="Main",
            expected_head_sha=initial,
            operation_id="main",
        ),
    )
    create = CreateProjectBranch(
        branch_id="review",
        name="Review",
        base_branch="main",
        expected_base_head_sha=initial,
        operation_id="fork",
    )
    registration = BranchRegistration(
        project_id="rg",
        repository=REPOSITORY,
        branch_id="review",
        name="Review",
        registered_head_sha=initial,
        operation_id="fork",
        actor_id="root",
        action="create",
        created_at=datetime.now(UTC),
    )
    value = await store.reserve(
        BranchReservation(
            registration=registration,
            request_sha256=branch_request_sha256("rg", REPOSITORY, "root", create),
            status="pending",
        )
    )
    git.create_branch(
        REPOSITORY, "review", initial
    )  # Crash window: Git succeeded, activation absent.
    results = await asyncio.gather(
        *(backend.register("rg", "root", create) for _ in range(2))
    )
    assert results == [value.registration, value.registration]
    assert (await store.get("rg", REPOSITORY, "review")).status == "active"
    assert git.head(REPOSITORY, "review") == initial
    assert git.git.read_file(initial, "core.ttl").content == b"Frozen"
    assert await store.collection.count_documents({}) == 2
