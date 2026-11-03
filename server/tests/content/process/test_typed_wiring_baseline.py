"""Spec: ADR-0043 D6, "old versions keep their validity (invariant 5)", and ratchet-baselines.
The typed fit rule leaves alone exactly the recorded Workflow versions it would refuse, which
a fresh install replays from the library's history; each entry is still refused without the
baseline and still held by a seed, so the list only shrinks; and any other version, even one
that differs only in its description, is checked in full. Pure; reads the seed folders."""

from __future__ import annotations

import hashlib
import tomllib
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.process import workflow_rules
from dmw.content.process.definition_rules import DefinitionContext, ResolvedItem
from dmw.content.process.graph.content_digests import content_digest
from dmw.content.process.workflow_rules import (
    TYPED_WIRING_BASELINE,
    recorded_before_typed_wiring,
    workflow_problems,
)
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_files import read_item_file
from dmw.kernel.refs import VersionRef
from dmw.seeding.change_set_history import read_history_folder
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import definitions_of, loaded_items
from tests.seed.seed_files import content_defaults

if TYPE_CHECKING:
    import pytest

    from dmw.content.process.definition_files import ProcessContent

SEEDS: Final = Path(__file__).resolve().parents[3] / "seed"
_TYPED_FIT: Final = "does not take every type"


def _blob(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def _every_seeded_version() -> dict[VersionRef, ProcessContent]:
    """The library history's versions and every seed's items, by exact reference."""
    versions: dict[VersionRef, ProcessContent] = {}
    for history in read_history_folder(SEEDS / "library" / "history"):
        for change_set in history.change_sets:
            for item in change_set.items:
                if item.file is not None:
                    data = item.file.encode()
                    content = read_item_file(data).content
                    versions[VersionRef.parse(f"{item.item_id}@{_blob(data)}")] = content  # type: ignore[assignment]
    for layers in (
        (SEEDS / "library" / "items",),
        (SEEDS / "rg" / "items", SEEDS / "rg" / "rg-derived" / "items"),
        (SEEDS / "annual-reports" / "items",),
    ):
        versions.update(
            definitions_of(loaded_items(*(layer for layer in layers if layer.exists())))
        )
    return versions


def _baseline() -> list[tuple[str, str]]:
    record = tomllib.loads(
        resources.files(workflow_rules.__package__).joinpath(TYPED_WIRING_BASELINE).read_text()
    )
    return [
        (version["reference"], version["digest"])
        for entry in record["version"]
        for version in entry["versions"]
    ]


def _context(versions: dict[VersionRef, ProcessContent]) -> DefinitionContext:
    def resolve(reference: VersionRef) -> ResolvedItem | None:
        content = versions.get(reference)
        return None if content is None else ResolvedItem(kind=content.item_kind, definition=content)

    return DefinitionContext(
        resolve=resolve,
        item_exists=lambda _kind, _item: True,
        catalogue=ThreadsStepCatalogue(),
        maximum_workflow_depth=content_defaults()["maximum_workflow_depth"],
    )


def test_each_entry_is_seeded_and_still_refused_without_the_baseline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    versions = _every_seeded_version()
    context = _context(versions)
    monkeypatch.setattr(workflow_rules, "recorded_before_typed_wiring", frozenset)
    for reference, digest in _baseline():
        content = versions.get(VersionRef.parse(reference))
        assert isinstance(content, WorkflowContent), f"no seed holds {reference}: remove it"
        assert content_digest(content) == digest, reference
        messages = [problem.message for problem in workflow_problems(content, "content", context)]
        assert any(_TYPED_FIT in message for message in messages), (
            f"{reference} fits now: remove it"
        )


def test_the_baseline_leaves_only_the_wiring_of_exactly_those_versions() -> None:
    versions = _every_seeded_version()
    context = _context(versions)
    reference, _digest = _baseline()[0]
    recorded = versions[VersionRef.parse(reference)]
    assert isinstance(recorded, WorkflowContent)
    changed = recorded.model_copy(update={"description": f"{recorded.description} Fictional."})

    assert not any(
        _TYPED_FIT in problem.message for problem in workflow_problems(recorded, "content", context)
    )
    assert any(
        _TYPED_FIT in problem.message for problem in workflow_problems(changed, "content", context)
    )
    assert len(recorded_before_typed_wiring()) == len(_baseline())
