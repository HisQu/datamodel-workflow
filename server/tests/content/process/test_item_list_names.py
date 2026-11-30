"""Spec: IM-RULES P-F (internal names and IDs never reach the screen) and P-21: a list names a
tool or skill as its item page does, never by the key an agent calls it by (review of 28 Nov:
item lists showed raw tool and skill identifiers). The key stays in the definition."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from dmw.api.routes.content.project_content.project_bodies import ItemVersionBody
from dmw.content.process.definition_files import parse_definition
from dmw.content.project.item_files import display_name
from dmw.content.project.item_kinds import ProjectItemKind
from tests.content.process.graph.process_shape_cases import new_version

ITEMS: Final = Path(__file__).parents[3] / "seed/library/items"


def test_a_skill_is_listed_and_shown_by_its_title() -> None:
    file = (ITEMS / "skills/ontology-lookup.md").read_bytes()
    skill = parse_definition(file).content
    assert display_name(ProjectItemKind.SKILL, file, "de") == "Ontology lookup"
    body = ItemVersionBody.of(new_version(skill), "de")
    assert body.name == "Ontology lookup"
    assert body.definition == skill, "the key an agent calls it by stays in the definition"


def test_a_skill_without_a_heading_keeps_its_name() -> None:
    skill = parse_definition((ITEMS / "skills/ontology-lookup.md").read_bytes()).content
    untitled = skill.model_copy(update={"body": "No heading, only instructions.\n## A section"})
    assert ItemVersionBody.of(new_version(untitled), "de").name == "ontology-lookup"


def test_a_tool_is_listed_by_its_translated_name_as_its_item_page_shows_it() -> None:
    source = (ITEMS / "tools/check-trigger-coverage.mjs").read_bytes()
    key_line = b'// name = "check_trigger_coverage"\n'
    assert source.count(key_line) == 2, "the seed's source and German names"
    head, translated = source.split(b'[translations."de"]\n', 1)
    file = (
        head
        + b'[translations."de"]\n'
        + translated.replace(key_line, b'// name = "Fiktive Abdeckung pr\xc3\xbcfen"\n', 1)
    )
    tool = parse_definition(file).content
    assert display_name(ProjectItemKind.TOOL, file, "de") == "Fiktive Abdeckung prüfen"
    assert (
        display_name(ProjectItemKind.TOOL, file, "de")
        == ItemVersionBody.of(new_version(tool), "de").name
    )
    assert display_name(ProjectItemKind.TOOL, file, "fr") == "check_trigger_coverage"
