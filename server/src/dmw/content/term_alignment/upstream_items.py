"""What a pinned item takes from its upstream file, by the item's kind (M6; built
provisionally 2026-12-03, awaiting Johannes; the pins are `upstream_modules.py`'s).

A pin binds one upstream file to one item. The file replaces the part of the item that holds
it, and the rest of the item stays as the project wrote it:

- an ontology module: the file is its Turtle;
- a Markdown artifact (a guide, a profile): the file is its text;
- a few-shot example (a worked example): the file is its expected output, as Turtle;
- a shapes graph: the file is its Turtle; its header (inference, the shapes that judge the
  recorded graph) stays the project's (checks.md DR-3);
- a derivation rule: the file is its SPARQL (checks.md DR-1);
- a skill: the file is an Agent Skills `SKILL.md`, whose frontmatter gives the skill's name
  and description and whose body its instructions (`read_skill_file`); its bundled files
  stay as the project bound them (built provisionally 2026-12-07, awaiting Johannes).

An item of any other kind takes no file. Pure.
"""

from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType
from dmw.content.process.skill_rendering import read_skill_file
from dmw.content.process.skills import SkillContent
from dmw.content.project.item_contents import (
    DerivationRuleContent,
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from pydantic import JsonValue

    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.kernel.ids import ItemId

PINNED_KINDS: Final = (
    ProjectItemKind.ONTOLOGY_MODULE,
    ProjectItemKind.ARTIFACT,
    ProjectItemKind.FEW_SHOT_EXAMPLE,
    ProjectItemKind.SKILL,
    ProjectItemKind.SHAPES,
    ProjectItemKind.DERIVATION_RULE,
)
"""The kinds of item a pin may bind a file to."""


def with_upstream_file(item_id: str, content: AnyItemContent, text: str) -> AnyItemContent:
    """`content` holding the upstream file `text` where its kind keeps it; `INVALID_VALUE`
    naming the item when its kind takes no file."""
    match content:
        case OntologyModuleContent() | ShapesContent():
            return content.model_copy(update={"turtle": text})
        case DerivationRuleContent():
            return content.model_copy(update={"sparql": text})
        case FewShotExampleContent():
            return content.model_copy(update={"output_turtle": text})
        case ArtifactContent(media_type=ArtifactMediaType.MARKDOWN):
            return content.model_copy(update={"content": text})
        case SkillContent():
            return skill_from_file(item_id, content.model_dump(mode="json", by_alias=True), text)
        case _:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The pins bind a file to item {item_id}, which takes none: only an ontology "
                "module, a shapes graph, a derivation rule, a Markdown artifact, a few-shot "
                "example or a skill follows an upstream file.",
                details={"rule": "pinned_kind", "item": item_id},
            )


def imported_item(
    item_id: str, content: AnyItemContent, text: str, release_of: Callable[[str], str | None]
) -> AnyItemContent:
    """What an import stores: `content` holding the upstream file `text`
    (`with_upstream_file`), a module renamed to the release its new file names
    (`refreshed_name`); `release_of` reads a module's Turtle's release (built provisionally
    2026-12-09, awaiting acceptance)."""
    taken = with_upstream_file(item_id, content, text)
    if not isinstance(content, OntologyModuleContent):
        return taken
    name = refreshed_name(content.name, release_of(content.turtle), release_of(text))
    return taken.model_copy(update={"name": name})


def refreshed_name(name: str, old_release: str | None, new_release: str | None) -> str:
    """An imported item's name for its new file: the release the old file named
    (`owl:versionInfo`), where the name says it as a whole word, replaced by the one the new
    file names, so "Core 0.8.1" holding release 0.12.1 becomes "Core 0.12.1". A name that
    doesn't say the old release, or a file that names none, keeps the name."""
    if old_release is None or new_release is None or old_release == new_release:
        return name
    said = re.compile(rf"(?<![0-9A-Za-z.]){re.escape(old_release)}(?![0-9A-Za-z])")
    return said.sub(lambda _: new_release, name, count=1)


def derived_item_sha256(
    item_files: ItemFileCodec, item_id: ItemId, content: AnyItemContent, text: str
) -> str:
    """The SHA-256 of the stored file `content` becomes with the upstream file `text`: what a
    pin's `item_sha256` names for an item imported from that file."""
    derived = with_upstream_file(str(item_id), content, text)
    return hashlib.sha256(item_files.serialise(item_id, derived)).hexdigest()


def skill_from_file(item_id: str, kept: Mapping[str, JsonValue], text: str) -> SkillContent:
    """A skill of the `kept` fields (its bundled files, its lifecycle) with the name,
    description and instructions of the `SKILL.md` `text`; `INVALID_VALUE` naming the item
    when the file gives a value a skill may not hold."""
    fields = read_skill_file(text)
    try:
        return SkillContent.model_validate(
            {
                **kept,
                "name": fields.name,
                "description": fields.description,
                "body": fields.body,
            }
        )
    except ValidationError as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The SKILL.md bound to item {item_id} gives a name or description a skill may "
            "not hold: a name of lowercase letters, digits and single hyphens, and a "
            "description of one line.",
            details={"rule": "skill_file", "item": item_id},
        ) from error
