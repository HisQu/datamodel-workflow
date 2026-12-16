"""What an import and a publication do with a pinned file's licence (built provisionally
2026-12-09, awaiting acceptance; the orchestrator's contract and its readings of the CC ND 4.0
legal code that day):

- an import records the licence its file declares, shows a changed licence in its review and
  renames the module to its file's new release, as an edit of its own change set;
- a pinned module may be changed in DMW, and the review shows it changed; but no publication
  carries a changed module whose licence forbids sharing derivatives, unless the pin records
  the licensor's permission covers publishing changes; an unchanged one is published as its
  owners published it;
- an import is checked against the whole project, so a new file that makes a project's worked
  example contradictory fails the import's own check, as any other change would.

All data is fictional; the upstream is a local repository."""

from __future__ import annotations

import hashlib
from datetime import date
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.release_sources import ContentReleaseSources
from dmw.content.process.bindings import ModuleKind
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import (
    CreateItem,
    FewShotExampleContent,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.term_alignment.upstream_modules import (
    UPSTREAM_MODULES_ROLE,
    UPSTREAM_MODULES_SCHEMA,
    LicencePermission,
    UpstreamModule,
    UpstreamModules,
)
from dmw.kernel.checks import CheckKind, CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.rdf import Iri
from tests.content.ontology_releases.test_prepare_release import RECORD, _merged
from tests.content.process.test_project_libraries import bindings_artifact, merged
from tests.content.term_alignment.upstream_follow_support import (
    PATH,
    _followed,
    _merge,
    _module,
    _pinned_project,
    settings,  # noqa: F401 - the fixture that allows a local upstream
)
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.content.public.project import CheckRun
    from dmw.data.knowledge.graphs.release_graphs import ModelModule
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = pytest.mark.asyncio

ND: Final = "https://creativecommons.org/licenses/by-nc-nd/4.0/"
BY: Final = "https://creativecommons.org/licenses/by/4.0/"
CORE: Final = "https://example.invalid/fictional/core#"


def _file(release: str, licence: str, *extra: str) -> str:
    return (
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "@prefix dcterms: <http://purl.org/dc/terms/> .\n"
        f'<https://example.invalid/fictional/core> a owl:Ontology ; owl:versionInfo "{release}" ;\n'
        f"    dcterms:license <{licence}> .\n"
        f"<{CORE}Office> a owl:Class .\n<{CORE}Feast> a owl:Class .\n" + "".join(extra)
    )


async def _imported_under_nd(
    content: ContentModule, tmp_path: Path
) -> tuple[ProjectId, ItemId, CollectionVersionRef]:
    """A project whose module "Fictional core 0.1.0" was imported again at release 0.2.0,
    whose file declares CC BY-NC-ND 4.0, and merged."""
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(
        content, upstream, text=_file("0.1.0", BY), name="Fictional core 0.1.0"
    )
    upstream.commit("main", {PATH: _file("0.2.0", ND).encode()})
    imported = await _followed(content, project)
    assert imported is not None
    await _merge(content, imported)
    return project, module, await content.project_content.latest_version(project)


async def test_an_import_records_the_files_licence_shows_its_change_and_renames_the_module(
    content_module: ContentModule, tmp_path: Path
) -> None:
    content = content_module
    upstream = GitUpstream(tmp_path / "upstream")
    project, _ = await _pinned_project(
        content, upstream, text=_file("0.1.0", BY), name="Fictional core 0.1.0"
    )
    upstream.commit("main", {PATH: _file("0.2.0", ND).encode()})

    proposal = await _followed(content, project)
    assert proposal is not None
    (update,) = await content.term_alignments.module_updates(proposal.record.change_set_id)
    renamed = [
        item.name for item in proposal.diff.items if item.kind is ProjectItemKind.ONTOLOGY_MODULE
    ]
    await _merge(content, proposal)
    version = await content.project_content.latest_version(project)
    pins = await content.term_alignments.upstream_pins(version)

    # Johannes, 16 Dec: the version is the file's, not the name's.
    assert renamed == ["Fictional core"], "offered in the change set, not stored silently"
    assert (update.old_licence, update.licence) == (None, "CC BY-NC-ND 4.0"), (
        "the review shows the licence the new file declares before the merge"
    )
    assert pins is not None
    assert [pin.licence for pin in pins.modules] == ["CC BY-NC-ND 4.0"]
    assert await content.term_alignments.modified_upstream(version) == frozenset(), (
        "the renamed module is still the imported file's"
    )
    await content.term_alignments.require_shareable(version)  # unchanged: published as is


async def test_a_changed_no_derivatives_module_is_shown_changed_and_published_only_with_permission(
    content_module: ContentModule, tmp_path: Path
) -> None:
    content = content_module
    project, module, _ = await _imported_under_nd(content, tmp_path)

    chapter = _file("0.2.0", ND, f"<{CORE}Chapter> a owl:Class .\n")
    edit = await merged(
        content, project, [ReplaceItem(module, _module(chapter, "Fictional core 0.2.0"))]
    )
    (changed,) = await content.term_alignments.upstream_changes(edit.record.change_set_id)
    version = await content.project_content.latest_version(project)
    with pytest.raises(DmwError) as refused:
        await _release_graphs(content, version)

    assert (changed.name, changed.pin.licence, changed.shareable) == (
        "Fictional core 0.2.0",
        "CC BY-NC-ND 4.0",
        False,
    ), "the edit is allowed, and its review says the module now differs from upstream"
    assert await content.term_alignments.modified_upstream(version) == {str(module)}
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert (refused.value.details or {}).get("rule") == "no_derivatives"

    await _permitted(content, project, version)
    carried = await _release_graphs(content, await content.project_content.latest_version(project))
    assert [str(graph.reference.item_id) for graph in carried] == [str(module)]


async def _release_graphs(
    content: ContentModule, version: CollectionVersionRef
) -> Sequence[ModelModule]:
    """The model graphs a dataset release, its package download or export carries."""
    return await ContentReleaseSources(content).model_modules(
        version, blank_node=lambda _reference, label: Iri(f"https://example.invalid/b/{label}")
    )


async def _permitted(
    content: ContentModule, project: ProjectId, version: CollectionVersionRef
) -> None:
    """The pins again, each with the licensor's permission to publish changes."""
    listing = await content.project_content.list_items(version, offset=0, limit=50)
    (artifact,) = (item for item in listing.items if item.name == "Upstream modules")
    pins = await content.term_alignments.upstream_pins(version)
    assert pins is not None
    permission = LicencePermission(
        granted_by="Fictional Ontology Team",
        granted_on=date(2026, 12, 9),
        scope="Publishing changed versions, recorded at https://example.invalid/fictional/p",
        allows_publishing_changes=True,
    )
    granted = UpstreamModules(
        modules=tuple(pin.model_copy(update={"permission": permission}) for pin in pins.modules)
    )
    await merged(
        content, project, [ReplaceItem(artifact.reference.item_id, _pins_artifact(granted))]
    )


def _pins_artifact(pins: UpstreamModules) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Upstream modules",
            "description": "Where the fictional core comes from.",
            "media_type": "application/json",
            "schema": UPSTREAM_MODULES_SCHEMA,
            "derived_from": [],
            "content": pins.model_dump(mode="json", exclude_none=True),
        }
    )


@pytest.mark.parametrize("changed", [True, False])
async def test_an_ontology_release_never_carries_a_changed_no_derivatives_module(
    content_module: ContentModule, *, changed: bool
) -> None:
    """The module the release publishes, pinned under CC BY-ND 4.0: refused once it differs
    from the file it was imported from, released as imported. A module the project writes
    itself is released whatever it holds (`test_prepare_release`)."""
    content = content_module
    project = ProjectId.generate()
    _, module, target = await _merged(content, expected=True, project=project)
    stored = await content.project_content.item_file(module)
    pin = UpstreamModule(
        module=str(module.item_id),
        repository="https://github.com/Fictional/Ontology",
        commit="a" * 40,
        path="src/core.ttl",
        sha256="b" * 64,
        item_sha256="0" * 64 if changed else hashlib.sha256(stored).hexdigest(),
        licence="CC BY-ND 4.0",
    )
    pins_id = ItemId.generate()
    await merged(
        content,
        project,
        [CreateItem(_pins_artifact(UpstreamModules(modules=(pin,))), item_id=pins_id)],
    )
    roles = {UPSTREAM_MODULES_ROLE: str(pins_id)}
    await merged(content, project, [CreateItem(bindings_artifact(ModuleKind.PROJECT, roles=roles))])
    latest = await content.project_content.latest_version(project)

    async def prepare() -> object:
        return await content.ontology_releases.prepare(
            version=latest, module=module, target=target, documentation=b"<html/>", record=RECORD
        )

    if not changed:
        await prepare()
        return
    with pytest.raises(DmwError) as refused:
        await prepare()
    assert (refused.value.details or {}).get("rule") == "no_derivatives"


async def test_an_import_that_makes_project_data_contradictory_fails_its_own_check(
    content_module: ContentModule, tmp_path: Path
) -> None:
    """The import is checked as every change set is: the whole model with the project's
    worked examples as data, so a new file that makes one contradictory fails the import's own
    consistency check, which blocks a merge outright (Q-40; `test_reviews`)."""
    content = content_module
    upstream = GitUpstream(tmp_path / "upstream")
    project, _ = await _pinned_project(content, upstream, text=_file("0.1.0", BY))
    before = await merged(content, project, [CreateItem(_vita())])
    disjoint = f"<{CORE}Office> owl:disjointWith <{CORE}Feast> .\n"
    upstream.commit("main", {PATH: _file("0.2.0", BY, disjoint).encode()})

    proposal = await _followed(content, project)

    assert proposal is not None
    assert proposal.check_run is not None
    assert before.check_run is not None
    assert _failed_consistency(before.check_run) == [], "release 0.1.0 holds the vita"
    assert _failed_consistency(proposal.check_run) != [], (
        "the worked example is data of the import's own check"
    )


def _failed_consistency(run: CheckRun) -> list[str]:
    return [
        result.check_id
        for result in run.results
        if result.kind is CheckKind.CONSISTENCY and result.status is CheckStatus.FAILED
    ]


def _vita() -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name="A fictional worked vita",
        input_text="Fictional head (supplic.).",
        source=None,
        output_turtle=(
            f"<https://example.invalid/fictional/data#Vita> a <{CORE}Office> , <{CORE}Feast> .\n"
        ),
        notes="Consistent with release 0.1.0 only.",
        tags=(),
    )
