"""Offline adapter proof uses real Git objects and ref CAS, without GitHub or DB."""

from dataclasses import replace

import pytest
from fastapi import FastAPI, Header
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    StateConflict,
)
from datamodel_workflow.datamodel.snapshots.errors import (
    MovedTagError,
    StaleSnapshotError,
)
from datamodel_workflow.datamodel.snapshots.models import SourceRequest, git_blob_sha
from datamodel_workflow.generation.prompts import personal_prompt_path
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.routes.prompts import create_prompt_router
from datamodel_workflow.runtime.demo_sources.git import (
    LocalGitPublisher,
    LocalGitSnapshotSource,
    initialize_demo_repository,
)
from datamodel_workflow.runtime.demo_sources.personal import LocalGitPersonalPrompts
from datamodel_workflow.runtime.demo_sources.repository import LocalGitRepository
from tests.support.publication import real_release_bundle
from tests.support.snapshots import cache

REPOSITORY = "HisQu/fictional-demo"
DATE = "2026-10-03T00:00:00Z"


@pytest.fixture
def installed(tmp_path):
    candidate, _ = real_release_bundle()
    files = {
        **candidate.source_files,
        "unchanged.bin": b"\0binary\xff\r\n",
        "nested/kept.txt": b"unselected nested file",
    }
    original = initialize_demo_repository(tmp_path, files, repository=REPOSITORY)
    return (
        tmp_path,
        files,
        replace(candidate, repository=REPOSITORY, expected_head=original),
        LocalGitPublisher(tmp_path, REPOSITORY),
        LocalGitSnapshotSource(cache(), tmp_path, REPOSITORY),
    )


def test_publication_commits_are_real_deterministic_and_preserve_unselected_bytes(
    installed,
):
    _, files, candidate, publisher, source = installed
    content = b"new exact source bytes\n"
    committed = publisher.commit(candidate, {"own.ttl": content}, DATE)
    assert publisher.commit(candidate, {"own.ttl": content}, DATE) == committed
    assert committed != candidate.expected_head
    assert publisher.head(REPOSITORY, "main") == candidate.expected_head
    publisher.advance(REPOSITORY, "main", committed)
    publisher.advance(REPOSITORY, "main", committed)
    publisher.create_tag(REPOSITORY, "v1", committed)
    publisher.create_tag(REPOSITORY, "v1", committed)
    assert publisher.tag(REPOSITORY, "v1") == committed
    assert source.resolve_ref(REPOSITORY, "tag", "v1").commit_sha == committed
    pinned = source.read_pinned_file(REPOSITORY, committed, "own.ttl")
    assert pinned.content == content
    assert pinned.expected_blob_sha == git_blob_sha(content)
    assert (
        source.read_pinned_file(REPOSITORY, committed, "unchanged.bin").content
        == files["unchanged.bin"]
    )
    assert (
        source.read_pinned_file(REPOSITORY, committed, "import.ttl").content
        == files["import.ttl"]
    )
    assert (
        source.read_pinned_file(REPOSITORY, candidate.expected_head, "own.ttl").content
        == files["own.ttl"]
    )
    assert source.last_pinned_file_change(REPOSITORY, committed, "own.ttl") == DATE


def test_restart_preserves_published_head_and_verifies_original_fixture(installed):
    root, files, candidate, publisher, source = installed
    committed = publisher.commit(candidate, {"own.ttl": b"published"}, DATE)
    publisher.advance(REPOSITORY, "main", committed)
    (root / "own.ttl").write_bytes(b"mutable filesystem is not a snapshot")
    assert (
        initialize_demo_repository(root, files, repository=REPOSITORY)
        == candidate.expected_head
    )
    assert publisher.head(REPOSITORY, "main") == committed

    assert (
        source.read_pinned_file(REPOSITORY, committed, "own.ttl").content
        == b"published"
    )
    with pytest.raises(IntegrityViolation):
        initialize_demo_repository(
            root, {**files, "own.ttl": b"changed fixture"}, repository=REPOSITORY
        )
    assert publisher.head(REPOSITORY, "main") == committed


@pytest.mark.parametrize("advance_before_restart", [False, True])
def test_interrupted_seed_initialization_resumes_only_the_exact_seed_head(
    tmp_path,
    monkeypatch,
    advance_before_restart,
):
    candidate, _ = real_release_bundle()
    files = candidate.source_files
    actual_update = LocalGitRepository.update

    def interrupt_fixture_ref(self, reference, commit, previous, *, code):
        if reference == "refs/dmw/fixture":
            raise RuntimeError("Interrupted after the actual seed branch update")
        actual_update(self, reference, commit, previous, code=code)

    with monkeypatch.context() as fault:
        fault.setattr(LocalGitRepository, "update", interrupt_fixture_ref)
        with pytest.raises(RuntimeError, match="after the actual seed branch update"):
            initialize_demo_repository(tmp_path, files, repository=REPOSITORY)

    publisher = LocalGitPublisher(tmp_path, REPOSITORY)
    seed = publisher.head(REPOSITORY, "main")
    assert (
        publisher.git.run("rev-parse", "--verify", "refs/dmw/fixture", optional=True)
        is None
    )
    if advance_before_restart:
        candidate = replace(candidate, repository=REPOSITORY, expected_head=seed)
        committed = publisher.commit(
            candidate, {"own.ttl": b"published after interruption"}, DATE
        )
        publisher.advance(REPOSITORY, "main", committed)
        with pytest.raises(StateConflict) as conflict:
            initialize_demo_repository(tmp_path, files, repository=REPOSITORY)
        assert conflict.value.code == "demo.initialization_conflict"
        assert publisher.head(REPOSITORY, "main") == committed
        assert (
            publisher.git.run(
                "rev-parse", "--verify", "refs/dmw/fixture", optional=True
            )
            is None
        )
    else:
        assert (
            initialize_demo_repository(tmp_path, files, repository=REPOSITORY) == seed
        )
        assert publisher.head(REPOSITORY, "main") == seed
        assert publisher.git.object("refs/dmw/fixture") == seed
        assert (
            initialize_demo_repository(tmp_path, files, repository=REPOSITORY) == seed
        )


def test_conflicting_branch_and_immutable_tag_cannot_overwrite_existing_release(
    installed,
):
    _, _, candidate, publisher, _ = installed
    first = publisher.commit(candidate, {"own.ttl": b"first"}, DATE)
    second = publisher.commit(candidate, {"own.ttl": b"second"}, DATE)
    publisher.advance(REPOSITORY, "main", first)
    with pytest.raises(StateConflict, match="branch changed"):
        publisher.advance(REPOSITORY, "main", second)
    publisher.create_tag(REPOSITORY, "v1", first)
    with pytest.raises(StateConflict) as conflict:
        publisher.create_tag(REPOSITORY, "v1", second)
    assert conflict.value.code == "publication.tag.commit_conflict"
    assert publisher.head(REPOSITORY, "main") == first
    assert publisher.tag(REPOSITORY, "v1") == first


def test_freshness_checks_and_moved_tag_detection_use_actual_refs(installed):
    _, _, candidate, publisher, source = installed
    previous = source.resolve_ref(REPOSITORY, "branch", "main")
    publisher.create_tag(REPOSITORY, "v1", candidate.expected_head)
    original_tag = source.resolve_ref(REPOSITORY, "tag", "v1")
    committed = publisher.commit(candidate, {"own.ttl": b"moved"}, DATE)
    publisher.advance(REPOSITORY, "main", committed)
    with pytest.raises(StaleSnapshotError):
        source.require_fresh_for_publish(previous)
    # Deliberate out-of-band tampering; the public publisher refuses moved tags.
    publisher.git.update(
        "refs/tags/v1", committed, candidate.expected_head, code="test.tampering"
    )
    assert source.resolve_ref(REPOSITORY, "tag", "v1").ref_moved
    with pytest.raises(MovedTagError):
        source.require_fresh_for_publish(original_tag)


@pytest.mark.parametrize("path", ["unchanged.bin", "nested"])
def test_new_owned_path_cannot_overwrite_an_existing_unowned_tree_entry(
    installed, path
):
    _, _, candidate, publisher, _ = installed
    validation = replace(candidate.validation, candidate_owned_paths=(path,))
    candidate = replace(
        candidate,
        validation=validation,
        source_files={**candidate.source_files, path: b"overwrite"},
    )
    with pytest.raises(InvalidRequest) as conflict:
        publisher.commit(candidate, candidate.source_files, DATE)
    assert conflict.value.code == "publication.source.already_exists"


def test_ref_invalidation_during_actual_git_resolution_rechecks_new_head(
    installed, monkeypatch
):
    _, _, candidate, publisher, source = installed
    committed = publisher.commit(candidate, {"own.ttl": b"new head"}, DATE)
    actual_object = source.git.object
    moved = False

    def race(selector, object_type="commit"):
        nonlocal moved
        result = actual_object(selector, object_type)
        if selector == "refs/heads/main" and not moved:
            moved = True
            publisher.advance(REPOSITORY, "main", committed)
            source.invalidate(REPOSITORY, ref_type="branch", ref_name="main")
        return result

    monkeypatch.setattr(source.git, "object", race)
    assert source.resolve_ref(REPOSITORY, "branch", "main").commit_sha == committed


@pytest.mark.parametrize("path", ["../secret", "a\\b", "a\0b", "a\nb"])
def test_snapshot_path_validation_and_repository_identity_precede_reads(
    installed, path
):
    _, _, candidate, _, source = installed
    with pytest.raises((ValueError, InvalidRequest)):
        source.read_pinned_file(REPOSITORY, candidate.expected_head, path)
    with pytest.raises(InvalidRequest) as denied:
        source.read_pinned_file("HisQu/another", candidate.expected_head, "own.ttl")
    assert denied.value.code == "publication.repository.adapter_mismatch"


def test_personal_save_shares_real_git_cas_and_exact_directory_history(installed):
    root, _, candidate, publisher, source = installed
    prompts = LocalGitPersonalPrompts(root, REPOSITORY)
    path = personal_prompt_path("alice", "custom")
    assert prompts.read(REPOSITORY, "main", path).content is None
    first = prompts.write(REPOSITORY, "main", path, "first", None)
    second = prompts.write(REPOSITORY, "main", path, "second", first.blob_sha)
    assert publisher.head(REPOSITORY, "main") == second.commit_sha
    assert (
        source.read_pinned_file(REPOSITORY, first.commit_sha, path).content == b"first"
    )
    assert (
        source.read_pinned_file(REPOSITORY, second.commit_sha, path).content
        == b"second"
    )
    assert (
        source.list_pinned_directory(
            REPOSITORY, candidate.expected_head, "prompts/personal/alice"
        )
        == ()
    )
    entries = source.list_pinned_directory(
        REPOSITORY, second.commit_sha, "prompts/personal/alice"
    )
    assert [(entry.path, entry.blob_sha) for entry in entries] == [
        (path, second.blob_sha)
    ]
    with pytest.raises(StateConflict) as conflict:
        prompts.write(REPOSITORY, "main", path, "stale", first.blob_sha)
    assert conflict.value.code == "prompt.write_conflict"
    with pytest.raises(InvalidRequest):
        prompts.write(REPOSITORY, "main", "own.ttl", "illegal", None)


@pytest.mark.asyncio
@pytest.mark.parametrize("race", [False, True])
async def test_personal_recipe_http_save_and_racing_write_conflict_are_native(
    installed,
    race,
):
    root, _, candidate, publisher, _ = installed
    prompts = LocalGitPersonalPrompts(root, REPOSITORY)
    app = FastAPI()

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app.dependency_overrides[get_authorized_user] = authorized
    recipe = "id: custom\nexternal_inputs: {saved: annotations}\nsteps:\n- id: review\n  kind: review\n  inputs: {target: external.saved}\n"

    def racing_write(repository, branch, path, content, expected):
        prompts.write(repository, branch, path, content + "# concurrent\n", expected)
        return prompts.write(repository, branch, path, content, expected)

    app.include_router(
        create_prompt_router(
            default_source=SourceRequest(
                REPOSITORY, "commit", candidate.expected_head, "own.ttl"
            ),
            modelling_source=None,
            write_branch="main",
            reader=prompts.read,
            writer=racing_write if race else prompts.write,
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app), base_url="http://test"
    ) as client:
        response = await client.put(
            "/api/pipelines/personal/custom",
            params={"repository": REPOSITORY},
            json={"content": recipe, "expected_blob_sha": None},
        )
    assert response.status_code == (409 if race else 200)
    if race:
        assert response.json()["detail"]["code"] == "prompt.write_conflict"
    assert publisher.head(REPOSITORY, "main") != candidate.expected_head
    assert prompts.read(
        REPOSITORY, "main", personal_prompt_path("alice", "custom")
    ).content == recipe + ("# concurrent\n" if race else "")


def test_factory_keeps_production_publisher_outside_explicit_demo(
    installed, monkeypatch
):
    from datamodel_workflow.runtime.github_publisher import (
        GitHubPublisher,
        get_git_publisher,
    )

    root, _, _, _, _ = installed
    monkeypatch.delenv("DMW_DEMO_ROOT", raising=False)
    assert isinstance(get_git_publisher(REPOSITORY), GitHubPublisher)
    monkeypatch.setenv("DMW_DEMO_ROOT", str(root))
    assert isinstance(get_git_publisher(REPOSITORY), LocalGitPublisher)
