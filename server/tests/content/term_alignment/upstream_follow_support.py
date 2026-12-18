"""Shared fixtures for the upstream-follow tests: a project whose ontology module is pinned to a
local, fictional upstream repository, and the checks that propose its new commits."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import (
    CreateItem,
    OntologyModuleContent,
    ProjectItemKind,
)
from dmw.content.term_alignment.upstream_modules import (
    UPSTREAM_MODULES_ROLE,
    UPSTREAM_MODULES_SCHEMA,
)
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.content.conftest import settings_for
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import AUTHOR, bindings_artifact, merged

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from dmw.content.term_alignment.upstream_imports import RequestedVersion
    from dmw.kernel.config import DmwSettings
    from tests.source_control.git_harness import GitUpstream

INSTALLATION: Final = UserId.generate()
PERSON: Final = UserId.generate()
PATH: Final = "src/core.ttl"
HEAD: Final = (
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "<https://example.invalid/fictional/core#Office> a owl:Class .\n"
)
CHAPTER: Final = "<https://example.invalid/fictional/core#Chapter> a owl:Class .\n"
FEAST: Final = "<https://example.invalid/fictional/core#Feast> a owl:Class .\n"
GUIDE_PATH: Final = "src/guide/extraction.md"
GUIDE: Final = "# Fictional extraction guide\n\nRule 1: quote the words.\n"


@pytest.fixture
def settings(tmp_path: Path) -> DmwSettings:
    """The test settings, with a local repository allowed as the upstream."""
    base = settings_for(tmp_path)
    hosting = base.content.hosting.model_copy(update={"allow_local_mirrors": True})
    return base.model_copy(update={"content": base.content.model_copy(update={"hosting": hosting})})


def _module(turtle: str, name: str = "Fictional core") -> OntologyModuleContent:
    return OntologyModuleContent(kind="ontology_module", name=name, turtle=turtle)


def _pin(
    module: ItemId, upstream: GitUpstream, commit: str, item_sha256: str | None, text: str = HEAD
) -> dict[str, str]:
    """A pin that follows `main` at `commit`, as an import writes it, with the stored item's
    hash, or as a pin written before item hashes, without."""
    return {
        "module": str(module),
        "repository": Path(upstream.remote).as_uri(),
        "commit": commit,
        "path": PATH,
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "ref": "main",
        **({} if item_sha256 is None else {"item_sha256": item_sha256}),
    }


def _pins(*pins: dict[str, str]) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Upstream modules",
            "description": "Where the fictional core comes from.",
            "media_type": "application/json",
            "schema": UPSTREAM_MODULES_SCHEMA,
            "derived_from": [],
            "content": {"modules": list(pins)},
        }
    )


async def _pinned_project(
    content: ContentModule,
    upstream: GitUpstream,
    *,
    item_hash: bool = True,
    text: str = HEAD,
    held: str | None = None,
    name: str = "Fictional core",
    beside: Sequence[CreateItem] = (),
    roles: Mapping[str, str] | None = None,
) -> tuple[ProjectId, ItemId]:
    """A project holding the upstream's file `text` as a module, pinned to its first commit;
    or holding `held` instead, which the pin's item hash then names, though the pinned
    commit's file is `text`. `beside` are created with the module, and `roles` bound with the
    pins."""
    first = upstream.commit("main", {PATH: text.encode()})
    project, module, pins = ProjectId.generate(), ItemId.generate(), ItemId.generate()
    view = await merged(
        content, project, [CreateItem(_module(held or text, name), item_id=module), *beside]
    )
    stored = await content.project_content.item_file(
        VersionRef.parse(new_reference(view, ProjectItemKind.ONTOLOGY_MODULE, name))
    )
    item_sha256 = hashlib.sha256(stored).hexdigest() if item_hash else None
    await merged(
        content,
        project,
        [CreateItem(_pins(_pin(module, upstream, str(first), item_sha256, text)), item_id=pins)],
    )
    bound = {UPSTREAM_MODULES_ROLE: str(pins), **(roles or {})}
    await merged(content, project, [CreateItem(bindings_artifact(ModuleKind.PROJECT, roles=bound))])
    return project, module


async def _followed(content: ContentModule, project: ProjectId) -> ChangeSetView | None:
    """One background check of the project's one followed repository."""
    version = await content.project_content.latest_version(project)
    followed: tuple[RequestedVersion, ...] = await content.upstream_imports.followed(version)
    (repository,) = followed
    return await content.upstream_imports.proposed_update(
        project, version, repository, actor=INSTALLATION
    )


async def _merge(content: ContentModule, view: ChangeSetView) -> None:
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Fictional."
    )


async def _asked(
    content: ContentModule, project: ProjectId, upstream: GitUpstream, ref: str = ""
) -> ChangeSetView | None:
    """A person's check from the data model page: the repository as shown, and a branch."""
    version = await content.project_content.latest_version(project)
    line = f"{Path(upstream.remote).as_uri()} {ref}".strip()
    return await content.upstream_imports.proposed_update(
        project, version, line, actor=PERSON, person=PERSON
    )


def _guide(text: str) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional extraction guide",
            "media_type": "text/markdown",
            "schema": "markdown",
            "derived_from": [],
            "content": text,
        }
    )


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
