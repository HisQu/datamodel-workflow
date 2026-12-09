"""The item kinds of a project's content and where each lives in a commit's tree (D-8).

    project-content.json                              format, collection ID
    ontology-modules/<shard>/<item id>.ttl            dmw-ontology-module/1
    shapes/<shard>/<item id>.ttl                      dmw-shapes/1
    competency-questions/<shard>/<item id>.json       dmw-competency-question/1
    few-shot-examples/<shard>/<item id>.json          dmw-few-shot-example/1 (reviews.md R-6)
    prompts/<shard>/<item id>.md                      dmw-prompt/1 (workflows.md W-1)
    label-lists/<shard>/<item id>.json                dmw-label-list/1
    steps/<shard>/<item id>.json                      dmw-step/2 (reads dmw-step/1)
    workflows/<shard>/<item id>.json                  dmw-workflow/2 (reads dmw-workflow/1)
    tools/<shard>/<item id>.mjs or .py                dmw-tool/1 (processes.md P-2)
    skills/<shard>/<item id>.md                       dmw-skill/1 (P-8)
    artifacts/<shard>/<item id>.md or .json           dmw-artifact/1 (P-7)
    capability-overrides/<shard>/<item id>.json       dmw-capability-overrides/1 (CAP-4)
    derivation-rules/<shard>/<item id>.rq             dmw-derivation-rule/1 (checks.md DR-1;
                                                      built provisionally, ADR-0048 Proposed)

Kind names are also what module A stores in curator assignments.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.domain.corpus_imports import CORPUS_CURATION_KIND
from dmw.content.versioning.ports import RepositoryPath
from dmw.content.versioning.sharded_paths import item_id_of_sharded_path, sharded_item_path
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.ids import ItemId

PROJECT_CONTENT_MANIFEST_PATH: Final = RepositoryPath("project-content.json")


class ProjectItemKind(StrEnum):
    ONTOLOGY_MODULE = "ontology_module"
    SHAPES = "shapes"
    COMPETENCY_QUESTION = "competency_question"
    FEW_SHOT_EXAMPLE = "few_shot_example"
    PROMPT = "prompt"
    LABEL_LIST = "label_list"
    STEP = "step"
    WORKFLOW = "workflow"
    TOOL = "tool"
    SKILL = "skill"
    ARTIFACT = "artifact"
    CAPABILITY_OVERRIDES = "capability_overrides"
    DERIVATION_RULE = "derivation_rule"

    @property
    def is_rdf_graph(self) -> bool:
        return self in _RDF_GRAPH_KINDS

    @property
    def is_process_definition(self) -> bool:
        """Prompts, label lists, steps, Workflows, tools, skills, artifacts (workflows.md
        W-1, processes.md) and capability overrides (capabilities.md CAP-4)."""
        return self in _PROCESS_DEFINITION_KINDS

    @property
    def is_executable(self) -> bool:
        """Code a connector runs on a member's PC: tools (processes.md P-2). Skills pin
        their tools, so a tool is reviewed as itself (reviews.md R-2, four eyes)."""
        return self is ProjectItemKind.TOOL


_RDF_GRAPH_KINDS: Final = frozenset({ProjectItemKind.ONTOLOGY_MODULE, ProjectItemKind.SHAPES})

CURATABLE_ITEM_KINDS: Final = (*(kind.value for kind in ProjectItemKind), CORPUS_CURATION_KIND)
"""Every item kind name a curator assignment can name: the project item kinds and corpora.
A project's creator curates them all where `[accounts.member_permissions] creator_curates`."""
_PROCESS_DEFINITION_KINDS: Final = frozenset(
    {
        ProjectItemKind.PROMPT,
        ProjectItemKind.LABEL_LIST,
        ProjectItemKind.STEP,
        ProjectItemKind.WORKFLOW,
        ProjectItemKind.TOOL,
        ProjectItemKind.SKILL,
        ProjectItemKind.ARTIFACT,
        ProjectItemKind.CAPABILITY_OVERRIDES,
    }
)


@dataclass(frozen=True, slots=True)
class ItemKindLayout:
    directory: RepositoryPath
    suffixes: tuple[str, ...]
    """The first is the kind's usual suffix; artifacts have one per media type."""

    @property
    def suffix(self) -> str:
        return self.suffixes[0]


ITEM_KIND_LAYOUTS: Final[Mapping[ProjectItemKind, ItemKindLayout]] = MappingProxyType(
    {
        ProjectItemKind.ONTOLOGY_MODULE: ItemKindLayout(
            RepositoryPath("ontology-modules"), (".ttl",)
        ),
        ProjectItemKind.SHAPES: ItemKindLayout(RepositoryPath("shapes"), (".ttl",)),
        ProjectItemKind.COMPETENCY_QUESTION: ItemKindLayout(
            RepositoryPath("competency-questions"), (".json",)
        ),
        ProjectItemKind.FEW_SHOT_EXAMPLE: ItemKindLayout(
            RepositoryPath("few-shot-examples"), (".json",)
        ),
        ProjectItemKind.PROMPT: ItemKindLayout(RepositoryPath("prompts"), (".md",)),
        ProjectItemKind.LABEL_LIST: ItemKindLayout(RepositoryPath("label-lists"), (".json",)),
        ProjectItemKind.STEP: ItemKindLayout(RepositoryPath("steps"), (".json",)),
        ProjectItemKind.WORKFLOW: ItemKindLayout(RepositoryPath("workflows"), (".json",)),
        ProjectItemKind.TOOL: ItemKindLayout(RepositoryPath("tools"), (".mjs", ".py")),
        ProjectItemKind.SKILL: ItemKindLayout(RepositoryPath("skills"), (".md",)),
        ProjectItemKind.ARTIFACT: ItemKindLayout(RepositoryPath("artifacts"), (".md", ".json")),
        ProjectItemKind.CAPABILITY_OVERRIDES: ItemKindLayout(
            RepositoryPath("capability-overrides"), (".json",)
        ),
        ProjectItemKind.DERIVATION_RULE: ItemKindLayout(
            RepositoryPath("derivation-rules"), (".rq",)
        ),
    }
)


@dataclass(frozen=True, slots=True)
class ItemLocation:
    """Which item a file is."""

    kind: ProjectItemKind
    item_id: ItemId


def item_path(kind: ProjectItemKind, item_id: ItemId, suffix: str | None = None) -> RepositoryPath:
    """The item's path; `suffix` chooses among a kind's suffixes (artifacts)."""
    layout = ITEM_KIND_LAYOUTS[kind]
    chosen = layout.suffix if suffix is None else suffix
    if chosen not in layout.suffixes:
        message = f"a {kind.value} item has no '{chosen}' files"
        raise ValueError(message)
    return sharded_item_path(layout.directory, item_id, chosen)


def item_paths(kind: ProjectItemKind, item_id: ItemId) -> tuple[RepositoryPath, ...]:
    """Every path the item may be at; one for most kinds."""
    layout = ITEM_KIND_LAYOUTS[kind]
    return tuple(sharded_item_path(layout.directory, item_id, suffix) for suffix in layout.suffixes)


def item_location_of_path(path: RepositoryPath) -> ItemLocation | None:
    """The item at `path`, or `None` for the manifest. Any other file is
    `STORED_CONTENT_INVALID`: a project content tree holds items and the manifest only."""
    if path == PROJECT_CONTENT_MANIFEST_PATH:
        return None
    top_directory = path.segments[0]
    for kind, layout in ITEM_KIND_LAYOUTS.items():
        if layout.directory.text == top_directory:
            suffix = next(
                (suffix for suffix in layout.suffixes if path.text.endswith(suffix)),
                layout.suffix,
            )
            return ItemLocation(
                kind=kind, item_id=item_id_of_sharded_path(layout.directory, path, suffix)
            )
    raise DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        "A file in the project content is neither the manifest nor an item.",
        details={"repository_path": path.text},
    )
