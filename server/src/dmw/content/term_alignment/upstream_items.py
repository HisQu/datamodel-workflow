"""What a pinned item takes from its upstream file, by the item's kind (M6; built
provisionally 2026-12-03, awaiting Johannes; the pins are `upstream_modules.py`'s).

A pin binds one upstream file to one item. The file replaces the part of the item that holds
it, and the rest of the item stays as the project wrote it:

- an ontology module: the file is its Turtle;
- a Markdown artifact (a guide, a profile): the file is its text;
- a few-shot example (a worked example): the file is its expected output, as Turtle.

An item of any other kind takes no file. Pure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType
from dmw.content.project.item_contents import FewShotExampleContent, OntologyModuleContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.content.project.item_contents import AnyItemContent

PINNED_KINDS: Final = (
    ProjectItemKind.ONTOLOGY_MODULE,
    ProjectItemKind.ARTIFACT,
    ProjectItemKind.FEW_SHOT_EXAMPLE,
)
"""The kinds of item a pin may bind a file to."""


def with_upstream_file(item_id: str, content: AnyItemContent, text: str) -> AnyItemContent:
    """`content` holding the upstream file `text` where its kind keeps it; `INVALID_VALUE`
    naming the item when its kind takes no file."""
    match content:
        case OntologyModuleContent():
            return content.model_copy(update={"turtle": text})
        case FewShotExampleContent():
            return content.model_copy(update={"output_turtle": text})
        case ArtifactContent(media_type=ArtifactMediaType.MARKDOWN):
            return content.model_copy(update={"content": text})
        case _:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The pins bind a file to item {item_id}, which takes none: only an ontology "
                "module, a Markdown artifact or a few-shot example follows an upstream file.",
                details={"rule": "pinned_kind", "item": item_id},
            )
