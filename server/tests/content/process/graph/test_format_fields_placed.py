"""Every field of the process item formats, and of the five resource formats the graph
describes since Q08, has a place (F16, a ratchet): the process graph projects it, or
`format_fields_baseline.toml` lists it with why not. A new format field fails
here until its author decides which; a group of unprojected fields only shrinks. Code only;
no data."""

from __future__ import annotations

import tomllib
import typing
from pathlib import Path
from typing import Final

from pydantic import BaseModel

from dmw.content.process.bindings import ProjectBindings
from dmw.content.process.definition_files import PROCESS_CONTENT_TYPES
from dmw.content.project.item_contents import (
    CompetencyQuestionContent,
    DerivationRuleContent,
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
)

_BASELINE: Final = Path(__file__).with_name("format_fields_baseline.toml")
_RESOURCE_CONTENT_TYPES: Final = (
    OntologyModuleContent,
    ShapesContent,
    CompetencyQuestionContent,
    FewShotExampleContent,
    DerivationRuleContent,
)
"""The formats of `resource_triples.RESOURCE_KINDS`."""


def _models(annotation: object, found: dict[str, type[BaseModel]]) -> None:
    """Every format model `annotation` reaches, by `<module>.<class>` below `dmw.content`."""
    if isinstance(annotation, typing.TypeAliasType):
        _models(annotation.__value__, found)
        return
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        name = f"{annotation.__module__.removeprefix('dmw.content.')}.{annotation.__qualname__}"
        if name not in found:
            found[name] = annotation
            for field in annotation.model_fields.values():
                _models(field.annotation, found)
        return
    for argument in typing.get_args(annotation):
        if argument is not Ellipsis:
            _models(argument, found)


def _format_fields() -> set[str]:
    found: dict[str, type[BaseModel]] = {}
    for root in (*PROCESS_CONTENT_TYPES, ProjectBindings, *_RESOURCE_CONTENT_TYPES):
        _models(root, found)
    return {f"{name}.{field}" for name, model in found.items() for field in model.model_fields}


def _placed() -> tuple[list[str], list[str]]:
    baseline = tomllib.loads(_BASELINE.read_text(encoding="utf-8"))
    projected = list(baseline["projected"]["fields"])
    unprojected = [field for group in baseline["unprojected"] for field in group["fields"]]
    return projected, unprojected


def test_every_format_field_is_projected_or_listed_with_a_reason() -> None:
    projected, unprojected = _placed()
    placed = [*projected, *unprojected]
    fields = _format_fields()

    assert sorted(fields - set(placed)) == [], (
        "New format fields: project each into the process graph and list it under "
        "[projected], or add it to an [[unprojected]] group whose reason fits."
    )
    assert sorted(set(placed) - fields) == [], "Fields the formats no longer have: remove them."
    assert sorted({field for field in placed if placed.count(field) > 1}) == []


def test_each_unprojected_group_says_why_and_whether_it_has_process_meaning() -> None:
    baseline = tomllib.loads(_BASELINE.read_text(encoding="utf-8"))

    assert [
        group["fields"][:1]
        for group in baseline["unprojected"]
        if not group.get("reason", "").strip() or not isinstance(group.get("process_meaning"), bool)
    ] == []
