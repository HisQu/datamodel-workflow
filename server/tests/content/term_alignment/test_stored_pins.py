"""Pins stored before admission refused them (the Sol re-check of 4a7846cd9): a pins artifact
that names one module twice is ambiguous, so it exempts no term from the alignment rules
(OMQ-8), whichever of its pins a reader takes. All data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CreateItem, ReplaceItem
from dmw.content.services.change_sets import edit_planning
from dmw.content.term_alignment.upstream_modules import UPSTREAM_MODULES_SCHEMA
from dmw.kernel.ids import ItemId
from tests.content.term_alignment.test_term_alignment import (
    AUTHOR,
    UPSTREAM_FEAST,
    _alignment_result,
    _artifact,
    _merged,
    _module,
    _project,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule

pytestmark = pytest.mark.asyncio


async def test_a_module_pinned_twice_gets_the_rules_when_it_is_edited(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    pins, upstream = ItemId.generate(), ItemId.generate()
    project, _module_id = await _project(content_module, upstream_pins=pins)
    twice: list[JsonValue] = [
        {
            "module": str(upstream),
            "repository": "https://fictional.example/upstream.git",
            "commit": commit * 40,
            "path": "src/feast.ttl",
            "sha256": "0" * 64,
            "item_sha256": "1" * 64,
        }
        for commit in ("a", "b")
    ]
    with monkeypatch.context() as before_admission:
        before_admission.setattr(edit_planning, "require_admissible_pin_edits", lambda _: None)
        await _merged(
            content_module,
            project,
            [
                CreateItem(_module(UPSTREAM_FEAST), item_id=upstream),
                ReplaceItem(
                    pins,
                    _artifact("Upstream modules", UPSTREAM_MODULES_SCHEMA, {"modules": twice}),
                ),
            ],
        )
    fair = 'up:Fair a owl:Class ; ex:trigger "Fest."@la .\n'

    edited = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Add a term to the module pinned twice, pins unchanged",
        edits=[ReplaceItem(upstream, _module(UPSTREAM_FEAST + fair))],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    (finding,) = _alignment_result(edited).findings
    assert finding.focus == "<https://fictional.example/upstream#Fair>"
