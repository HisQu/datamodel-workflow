"""Spec: an image check of 14 Dec (a new user's walk, w09 and w10): a German review named a
step "Extract person names" beside the Run pages' "Personennamen gewinnen". A change set's
item diff carries a process definition's names in its other languages, from its
`translations` (P-21), so a review names each item in its reader's language. Fictional content
only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.translations import Translation
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.kernel.ids import ProjectId, UserId
from tests.content.fictional_definitions import REVIEW_STEP
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule


@pytest.mark.asyncio
async def test_a_definitions_diff_names_it_in_each_of_its_languages(
    content_module: ContentModule,
) -> None:
    translated = REVIEW_STEP.definition.model_copy(
        update={
            "translations": {
                "de": Translation(name="Anmerkungen prüfen", description="Fiktiv: prüft sie.")
            }
        }
    )
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="A fictional step",
        edits=[CreateItem(REVIEW_STEP.model_copy(update={"definition": translated}))],
        actor=UserId.generate(),
        admit_pins=admit_any_pins,
    )

    [step] = [item for item in view.diff.items if item.kind is ProjectItemKind.STEP]
    assert step.name == "Review annotations"
    assert step.translated_names == (("de", "Anmerkungen prüfen"),)
