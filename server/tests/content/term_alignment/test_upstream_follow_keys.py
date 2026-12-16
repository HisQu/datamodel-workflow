"""Pinned upstream modules follow their repository in the background (design: Daniel's
ontology loop, gap 4; built provisionally 2026-11-30): a new commit on the branch the pins
follow is proposed once for review, under one key for its binding, whoever asks first, and a
commit the pins name is not; what waits for review is listed for the data model page until it
is merged. All data is fictional; the upstream is a local repository."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import (
    CreateItem,
    ProjectItemKind,
    ReplaceItem,
    read_item_file,
)
from dmw.content.term_alignment.upstream_imports import (
    FOLLOW_KEY_PREFIX,
    RequestedVersion,
    follow_key,
    legacy_follow_key,
)
from dmw.content.term_alignment.upstream_modules import (
    UPSTREAM_MODULES_SCHEMA,
    UpstreamModules,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId
from tests.content.process.test_project_libraries import merged
from tests.content.term_alignment.upstream_follow_support import (
    CHAPTER,
    FEAST,
    GUIDE,
    GUIDE_PATH,
    HEAD,
    INSTALLATION,
    PATH,
    PERSON,
    _asked,
    _followed,
    _guide,
    _merge,
    _module,
    _pin,
    _pinned_project,
    _pins,
    _sha,
    settings,  # noqa: F401 - the fixture that allows a local upstream
)
from tests.source_control.git_harness import GitUpstream
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

pytestmark = pytest.mark.asyncio


async def test_a_new_commit_is_proposed_once_and_a_commit_the_pins_name_not_at_all(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module_id = await _pinned_project(content_module, upstream)

    assert await _followed(content_module, project) is None, "the pins name main's commit"

    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    proposed = await _followed(content_module, project)
    again = await _followed(content_module, project)

    assert proposed is not None
    assert again is not None
    assert again.record.change_set_id == proposed.record.change_set_id, "one per commit"
    assert proposed.record.open_for_commits, "proposed for review, never merged"
    waiting = await content_module.project_change_sets.deciding_keyed(project, FOLLOW_KEY_PREFIX)
    assert [record.change_set_id for record in waiting] == [proposed.record.change_set_id]
    await _merge(content_module, proposed)
    assert await _followed(content_module, project) is None, "the pins name it now"
    merged = await content_module.project_change_sets.deciding_keyed(project, FOLLOW_KEY_PREFIX)
    assert merged == [], "a merged import waits no more"


async def test_a_person_and_the_background_check_open_one_change_set_for_a_commit(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module_id = await _pinned_project(content_module, upstream)

    assert await _asked(content_module, project, upstream) is None, "nothing new on main"

    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    asked = await _asked(content_module, project, upstream)
    background = await _followed(content_module, project)

    assert asked is not None
    assert background is not None
    assert background.record.change_set_id == asked.record.change_set_id, "one per commit"
    assert asked.record.opened_by == PERSON, "proposed by the person who asked"

    upstream.commit("main", {PATH: (HEAD + FEAST + CHAPTER).encode()})
    first = await _followed(content_module, project)
    later = await _asked(content_module, project, upstream)

    assert first is not None
    assert later is not None
    assert later.record.change_set_id == first.record.change_set_id, "the other way round"
    assert later.record.opened_by == INSTALLATION, "it stays the first proposer's"


async def test_a_person_and_the_background_check_asking_at_once_open_one_change_set(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module_id = await _pinned_project(content_module, upstream)
    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})

    asked, background = await asyncio.gather(
        _asked(content_module, project, upstream), _followed(content_module, project)
    )

    assert asked is not None
    assert background is not None
    assert asked.record.change_set_id == background.record.change_set_id, (
        "one change set per commit, whoever reserves its key first"
    )


async def test_no_caller_proposes_under_the_key_an_import_proposed_under(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module_id = await _pinned_project(content_module, upstream)
    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    asked = await _asked(content_module, project, upstream)
    assert asked is not None
    assert asked.record.client_key is not None

    with pytest.raises(DmwError) as refused:
        await content_module.project_change_sets.propose_change_set(
            project_id=project,
            title="Fictional change under the import's key",
            edits=[CreateItem(_module(HEAD + CHAPTER))],
            actor=PERSON,
            client_key=asked.record.client_key,
            admit_pins=admit_any_pins,
        )

    assert refused.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    kept = await content_module.project_change_sets.change_set_view(asked.record.change_set_id)
    assert kept.diff.head == asked.diff.head, "the import's change set is untouched"


async def test_a_check_resumes_what_it_proposed_before_its_key_was_shared(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream)
    new = upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    pins = UpstreamModules.model_validate({"modules": [_pin(module, upstream, str(new), None)]})
    remote = Path(upstream.remote).as_uri()
    earlier = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional change the hourly check proposed before 2 Dec",
        edits=[CreateItem(_module(HEAD + CHAPTER))],
        actor=INSTALLATION,
        client_key=follow_key(pins, RequestedVersion(remote, "main"), str(new)),
        admit_pins=admit_any_pins,
    )

    resumed = await _followed(content_module, project)

    assert resumed is not None
    assert resumed.record.change_set_id == earlier.record.change_set_id, "not refused hourly"


async def test_a_proposal_open_before_keys_named_the_binding_is_resumed_only_for_that_binding(
    content_module: ContentModule, tmp_path: Path
) -> None:
    """An import proposed before 3 Dec has a key without the binding: the next check resumes
    it while the pins bind what it bound; a file bound beside them makes a change set of its own."""
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream)
    new = upstream.commit("main", {PATH: (HEAD + FEAST).encode(), GUIDE_PATH: GUIDE.encode()})
    pins = UpstreamModules.model_validate({"modules": [_pin(module, upstream, str(new), None)]})
    earlier = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional import the hourly check proposed on 2 Dec",
        edits=[CreateItem(_module(HEAD + CHAPTER))],
        actor=INSTALLATION,
        client_key=legacy_follow_key(
            pins, RequestedVersion(Path(upstream.remote).as_uri(), "main"), str(new)
        ),
        key_shared=True,
        admit_pins=admit_any_pins,
    )

    resumed = await _followed(content_module, project)
    await _bind_a_guide(content_module, project, upstream, str(new))
    bound = await _followed(content_module, project)

    assert resumed is not None
    assert resumed.record.change_set_id == earlier.record.change_set_id, "not doubled"
    assert bound is not None
    assert bound.record.change_set_id != earlier.record.change_set_id, "it lacks the guide"


async def _bind_a_guide(
    content: ContentModule, project: ProjectId, upstream: GitUpstream, first: str
) -> None:
    """A guide, held as upstream's commit `first` writes it, pinned beside the module: the
    branch doesn't move, only the binding."""
    guide = ItemId.generate()
    await merged(content, project, [CreateItem(_guide(GUIDE), item_id=guide)])
    version = await content.project_content.latest_version(project)
    references = content.project_content.iter_item_references(version, ProjectItemKind.ARTIFACT)
    async for reference in references:
        held = read_item_file(await content.project_content.item_file(reference))
        if getattr(held.content, "schema_name", None) == UPSTREAM_MODULES_SCHEMA:
            break
    else:
        pytest.fail("the project pins nothing")
    modules = UpstreamModules.model_validate(getattr(held.content, "content", None)).modules
    added = {**_pin(guide, upstream, first, None), "path": GUIDE_PATH, "sha256": _sha(GUIDE)}
    pins = _pins(*(p.model_dump(mode="json", exclude_none=True) for p in modules), added)
    await merged(content, project, [ReplaceItem(held.item_id, pins)])
