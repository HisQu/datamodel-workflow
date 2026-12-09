"""A bounded content projection, keyed by immutable collection versions.

Git has an item-location index but no reference index. Build both discovery documents
and reverse references together once per version, never scan files per usage query.
The cache belongs to one content module; no data crosses installations or test stores.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.project_items import (
    CompetencyQuestionVersion,
    ProcessItemVersion,
    RdfItemVersion,
)
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_references import ReferencePurpose, structured_references
from dmw.content.process.discovery.ranking import DiscoverableItem, normalise
from dmw.content.process.prompts import PromptContent
from dmw.content.process.steps import StepContent
from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.project.project_repository import list_item_files, read_item_version
from dmw.kernel.bounded_cache import BoundedCache
from dmw.kernel.json_forms import compact_json_text, jcs_digest
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef

MAXIMUM_INDEXED_VERSIONS: Final = 16


@dataclass(frozen=True, slots=True)
class ProcessUsage:
    item: DiscoverableItem
    target: str
    path: str
    library: ProjectId | None = None
    """The pinned library project the consuming item belongs to; `None` for the project's
    own: a library's consumer is derived, not replaced (ADR-0037 D7)."""


@dataclass(frozen=True, slots=True)
class ProcessIndex:
    items: tuple[DiscoverableItem, ...]
    usages: dict[str, tuple[ProcessUsage, ...]]


@final
class ProcessIndexes:
    """The most recently read immutable versions' indexes; each is built once at a time."""

    __slots__ = ("_versions",)

    def __init__(self) -> None:
        self._versions: BoundedCache[str, ProcessIndex] = BoundedCache(MAXIMUM_INDEXED_VERSIONS)

    def at(
        self,
        version: CollectionVersionRef,
        store: VersionStore,
        codec: ItemFileCodec,
        catalogue: StepCatalogue,
        types: TypeModel,
    ) -> ProcessIndex:
        """The version's index; `types` are its data types, which declared defaults are read
        against (C1-01)."""
        return self._versions.get_or_build(
            str(version), lambda: _build_index(version, store, codec, catalogue, types)
        )


def _build_index(
    version: CollectionVersionRef,
    store: VersionStore,
    codec: ItemFileCodec,
    catalogue: StepCatalogue,
    types: TypeModel,
) -> ProcessIndex:
    versions = []
    for entry in list_item_files(store, version.commit):
        reference = VersionRef(item_id=entry.location.item_id, version=entry.file.blob)
        item = read_item_version(store, reference, codec)
        if item is not None:
            versions.append(item)
    current = {str(item.reference.item_id): str(item.reference) for item in versions}
    items = []
    reverse: dict[str, list[ProcessUsage]] = {}
    for versioned in versions:
        if isinstance(versioned, RdfItemVersion):
            body: dict[str, JsonValue] = {
                "name": versioned.name,
                "turtle": versioned.turtle,
                "inference": versioned.inference,
            }
            name, description = versioned.name, ""
            content = None
        else:
            content = versioned.content
            body = content.model_dump(mode="json", by_alias=True)
            name = (
                versioned.content.question
                if isinstance(versioned, CompetencyQuestionVersion)
                else versioned.content.name
            )
            definition = content.definition if isinstance(content, StepContent) else content
            description = getattr(definition, "description", None) or ""
        details = _details(body)
        if isinstance(content, StepContent):
            details["outputs"] = _step_outputs(content, store, codec, catalogue)
            definition_fields = body["definition"]
            if isinstance(definition_fields, dict):
                details.setdefault("input_slots", definition_fields.get("inputs", {}))
                details.setdefault("skills", [])
                details.setdefault(
                    "tools", [definition_fields["tool"]] if "tool" in definition_fields else {}
                )
                output = definition_fields.get("output")
                proposal = (
                    output
                    if isinstance(output, dict)
                    and (
                        output.get("kind") == "change_set"
                        or output.get("destination") == "content_change_set"
                    )
                    else None
                )
                details.setdefault("propose", proposal)
        executable = None
        if isinstance(content, ToolContent):
            executable = _digest(content.code)
        elif isinstance(content, PromptContent):
            executable = _digest(normalise(content.text))
        # The canonical blob includes item_id. Semantic equality must exclude identity.
        document = DiscoverableItem(
            versioned.reference,
            versioned.kind,
            name,
            description,
            details,
            jcs_digest(body),
            executable,
            _searchable_text(content),
        )
        items.append(document)
        if content is None:
            continue
        # EVERY: a use is also what an item was derived from or is a kind of (ADR-0037 D7).
        for path, target in structured_references(
            content, current, purpose=ReferencePurpose.EVERY, types=types
        ):
            usage = ProcessUsage(document, target, path)
            reverse.setdefault(target, []).append(usage)
            reverse.setdefault(target.split("@", 1)[0], []).append(usage)
    return ProcessIndex(tuple(items), {key: tuple(value) for key, value in reverse.items()})


def _searchable_text(content: object) -> str:
    if isinstance(content, ArtifactContent):
        return (
            content.content
            if isinstance(content.content, str)
            else compact_json_text(content.content)
        )
    if isinstance(content, PromptContent):
        return content.text
    return ""


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _details(body: dict[str, JsonValue]) -> dict[str, JsonValue]:
    definition = body.get("definition")
    fields = definition if isinstance(definition, dict) else body
    keys = (
        "kind",
        "inputs",
        "input_slots",
        "output",
        "outputs",
        "propose",
        "tools",
        "skills",
        "tool",
        "runtime",
        "steps",
        "exports",
        "placeholders",
        "parameters",
        "schema",
        "labels",
        "files",
        "tags",
    )
    return {key: fields[key] for key in keys if key in fields}


def _step_outputs(
    content: StepContent, store: VersionStore, codec: ItemFileCodec, catalogue: StepCatalogue
) -> dict[str, JsonValue]:
    definition = content.definition
    if isinstance(definition, ToolStepDefinition):
        reference = definition.tool_reference
        if isinstance(reference, BuiltinToolRef):
            interface = catalogue.builtin_tool(reference)
        else:
            tool = read_item_version(store, reference, codec)
            interface = (
                tool.content.interface()
                if isinstance(tool, ProcessItemVersion) and isinstance(tool.content, ToolContent)
                else None
            )
        parts = definition.output_part_kinds_for(interface.outputs) if interface else {}
    else:
        parts = definition.output_part_kinds()
    return {name: [kind.value for kind in sorted(kinds)] for name, kinds in parts.items()}
