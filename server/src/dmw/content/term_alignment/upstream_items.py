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
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.domain.item_values import fitted_name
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
from dmw.kernel.remote_addresses import remote_identity, shown_remote

if TYPE_CHECKING:
    from collections.abc import Mapping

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
_EXAMPLE_TAG_PREFIX: Final = "upstream:"
_MAXIMUM_TAG_LENGTH: Final = 100


def upstream_example_tag(repository: str) -> str:
    """The tag of every few-shot example an import pins from `repository`: `upstream:` and
    its host and path as `remote_identity` compares them, so one repository gives one tag
    however its pins write it. A step selects the examples by it (`TaggedExamples`), however
    many its curators pin later."""
    shown = shown_remote(remote_identity(repository))
    return f"{_EXAMPLE_TAG_PREFIX}{shown}"[:_MAXIMUM_TAG_LENGTH]


def with_upstream_file(item_id: str, content: AnyItemContent, text: str) -> AnyItemContent:
    """`content` holding the upstream file `text` where its kind keeps it; `INVALID_VALUE`
    naming the item when its kind takes no file."""
    match content:
        case OntologyModuleContent() | ShapesContent():
            return content.model_copy(update={"turtle": text})
        case DerivationRuleContent():
            # Validated, not copied: the rule's SPARQL is stored with its line ends normalised.
            return DerivationRuleContent.model_validate({**content.model_dump(), "sparql": text})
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


def imported_item(item_id: str, content: AnyItemContent, text: str) -> AnyItemContent:
    """What an import stores: `content` holding the upstream file `text`
    (`with_upstream_file`), a module's name without a version number (`unversioned`)."""
    taken = with_upstream_file(item_id, content, text)
    if not isinstance(content, OntologyModuleContent):
        return taken
    return taken.model_copy(update={"name": unversioned(content.name)})


_VERSION_NUMBER: Final = re.compile(
    r"\s*[(\[]?(?<![0-9A-Za-z./_-])v?[0-9]+(?:\.[0-9]+)+"
    r"(?:-(?:[0-9A-Za-z]*[0-9][0-9A-Za-z]*|(?i:dev|alpha|beta|rc|pre))(?:\.[0-9A-Za-z]+)*)?"
    r"(?:\+[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?"
    r"(?![0-9A-Za-z/_-]|\.[0-9])[)\]]?"
)
"""A version number a text says, whole, with the space before it and brackets around it:
digits with at least one dot, optionally after a `v`, with a SemVer pre-release that looks
like one (it holds a digit, or is dev, alpha, beta, rc or pre: `2.2.0-dev`, `1.0.0-rc.1`) and
build metadata (`2.1.0+179d14eb`). Never part of a word, a file name or a path in a link: a
number glued to a word ("2.0-compatible", "rgo-0.5.0") stays."""


def unversioned(text: str) -> str:
    """`text` without the version numbers it says: "RGO 0.11.0: core" becomes "RGO: core",
    "Core 0.8.1" becomes "Core". A module's name and the pins' description say no release:
    each file declares its own (`owl:versionInfo`), shown beside the module's name wherever
    it is listed, so neither goes stale (Johannes, 16 Dec: "the version is not in the
    filename but in the file itself"). A text that would be left empty keeps its words."""
    stripped = _VERSION_NUMBER.sub("", text).strip(" -\u2013:")
    return stripped or text


@dataclass(frozen=True, slots=True)
class EntryInput:
    """A corpus entry as a new example's input: its text and its document version."""

    text: str
    source: str
    """The document's `VersionRef`."""


def new_pinned_item(
    kind: ProjectItemKind,
    path: str,
    text: str,
    *,
    repository: str,
    entry: EntryInput | None = None,
) -> AnyItemContent:
    """A new item of `kind` holding the upstream file `text` at `path` of `repository`, as
    an import adds it (`upstream_changes`), named by its file name: a module, shapes graph
    (inference none, which its curators may change), derivation rule, Markdown guide, or
    few-shot example whose input is `entry`, tagged `upstream_example_tag`. Anything the
    file doesn't hold starts empty, and later imports keep what the curators set
    (`with_upstream_file`)."""
    name = fitted_name(path.rsplit("/", 1)[-1])
    source = shown_remote(repository)
    shell: AnyItemContent
    match kind:
        case ProjectItemKind.ONTOLOGY_MODULE:
            shell = OntologyModuleContent(kind="ontology_module", name=name, turtle="")
        case ProjectItemKind.SHAPES:
            shell = ShapesContent(kind="shapes", name=name, turtle="")
        case ProjectItemKind.DERIVATION_RULE:
            shell = DerivationRuleContent(kind="derivation_rule", name=name, sparql=text)
        case ProjectItemKind.ARTIFACT:
            shell = ArtifactContent.model_validate(
                {
                    "kind": "artifact",
                    "name": name,
                    "description": fitted_name(f"{path} from {source}.", 1000),
                    "media_type": "text/markdown",
                    "schema": "markdown",
                    "derived_from": [],
                    "content": "",
                }
            )
        case ProjectItemKind.FEW_SHOT_EXAMPLE if entry is not None:
            shell = FewShotExampleContent(
                kind="few_shot_example",
                name=name,
                input_text=entry.text,
                source=entry.source,
                output_turtle="",
                notes=f"{path} from {source}; the pins name its commit.",
                tags=(upstream_example_tag(repository),),
            )
        case _:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"An import pins no new {kind.value} ({path}).",
                details={"rule": "pinned_kind", "path": path},
            )
    return with_upstream_file(path, shell, text)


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
