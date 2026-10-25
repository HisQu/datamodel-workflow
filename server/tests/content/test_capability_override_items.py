"""`capability_overrides` items (capabilities.md CAP-4): canonical JSON that round-trips,
and entries checked against the configured vocabulary (CAP-5). Pure; fictional content."""

from __future__ import annotations

import json
from typing import Final

from dmw.content.process.definition_files import (
    DefinitionLimits,
    parse_definition,
    serialise_definition,
)
from dmw.content.process.definition_rules import DefinitionContext, definition_problems
from dmw.content.project.item_kinds import ProjectItemKind, item_location_of_path, item_path
from dmw.content.public.process import CapabilityOverridesContent
from dmw.kernel.ids import ItemId
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue

ITEM_ID: Final = ItemId.parse("0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8f01")
LIMITS: Final = DefinitionLimits(
    maximum_item_bytes=100_000,
    maximum_prompt_characters=10_000,
    maximum_labels_per_list=100,
    maximum_workflow_steps=20,
    maximum_workflow_depth=3,
    maximum_tool_file_bytes=100_000,
    maximum_skill_description_characters=1024,
)


def _content(*entries: dict[str, object]) -> CapabilityOverridesContent:
    return CapabilityOverridesContent.model_validate(
        {
            "kind": "capability_overrides",
            "name": "What our team checked",
            "description": "Fictional assertions.",
            "entries": list(entries),
        }
    )


TOOLS_ON_KISSKI: Final = {
    "route_kind": "api_key",
    "route_match": "chat-ai.*",
    "model_match": "fictional-open-*",
    "key": "tools",
    "value": True,
    "note": "Tried with a fictional step.",
}


def test_an_override_item_is_canonical_json_that_reads_back_the_same() -> None:
    content = _content(TOOLS_ON_KISSKI)
    written = serialise_definition(ITEM_ID, content, LIMITS)
    assert json.loads(written)["format"] == "dmw-capability-overrides/1"
    stored = parse_definition(written)
    assert stored.item_id == ITEM_ID
    assert stored.content == content
    path = item_path(ProjectItemKind.CAPABILITY_OVERRIDES, ITEM_ID)
    assert path.text.startswith("capability-overrides/")
    location = item_location_of_path(path)
    assert location is not None
    assert location.kind is ProjectItemKind.CAPABILITY_OVERRIDES


def test_entries_name_vocabulary_keys_with_values_of_their_type() -> None:
    context = DefinitionContext(
        resolve=lambda _reference: None,
        item_exists=lambda _kind, _item: False,
        catalogue=ThreadsStepCatalogue(),
        maximum_workflow_depth=3,
    )
    assert definition_problems(_content(TOOLS_ON_KISSKI), "content", context) == []
    wrong = _content(
        {**TOOLS_ON_KISSKI, "key": "telepathy"},
        {**TOOLS_ON_KISSKI, "key": "context_tokens", "value": "large"},
    )
    problems = definition_problems(wrong, "content", context)
    assert [problem.path for problem in problems] == ["content.entries[0]", "content.entries[1]"]
