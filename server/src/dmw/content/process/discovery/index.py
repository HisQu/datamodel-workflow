"""A bounded content projection, keyed by immutable collection versions.

Git has an item-location index but no reference index. Build both discovery documents
and reverse references together once per version, never scan files per usage query.
The cache belongs to one content module; no data crosses installations or test stores.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock
from typing import TYPE_CHECKING

from dmw.content.model.project_items import (
    CompetencyQuestionVersion,
    ProcessItemVersion,
    RdfItemVersion,
)
from dmw.content.process.discovery.ranking import DiscoverableItem, normalise
from dmw.content.process.prompts import PromptContent
from dmw.content.process.steps import StepContent
from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.project.project_repository import list_item_files, read_item_version
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pydantic import JsonValue

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import CollectionVersionRef

_REFERENCE = re.compile(r"^[0-9a-f-]{36}@[0-9a-f]{40}$")


@dataclass(frozen=True, slots=True)
class ProcessUsage:
    item: DiscoverableItem
    target: str
    path: str


@dataclass(frozen=True, slots=True)
class ProcessIndex:
    items: tuple[DiscoverableItem, ...]
    usages: dict[str, tuple[ProcessUsage, ...]]


class ProcessIndexes:
    """At most 16 immutable versions retained; concurrent builds are coalesced."""

    def __init__(self) -> None:
        self._versions: OrderedDict[str, ProcessIndex] = OrderedDict()
        self._lock = Lock()

    def at(
        self,
        version: CollectionVersionRef,
        store: VersionStore,
        codec: ItemFileCodec,
        catalogue: StepCatalogue,
    ) -> ProcessIndex:
        with self._lock:
            key = str(version)
            if key not in self._versions:
                self._versions[key] = _build_index(version, store, codec, catalogue)
            self._versions.move_to_end(key)
            while len(self._versions) > 16:
                self._versions.popitem(last=False)
            return self._versions[key]


def _build_index(
    version: CollectionVersionRef,
    store: VersionStore,
    codec: ItemFileCodec,
    catalogue: StepCatalogue,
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
            _digest(json.dumps(body, sort_keys=True, ensure_ascii=False)),
            executable,
        )
        items.append(document)
        for path, target in _references(body, current):
            usage = ProcessUsage(document, target, path)
            reverse.setdefault(target, []).append(usage)
            reverse.setdefault(target.split("@", 1)[0], []).append(usage)
    return ProcessIndex(tuple(items), {key: tuple(value) for key, value in reverse.items()})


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


def _references(
    value: JsonValue, current: dict[str, str], path: str = ""
) -> Iterator[tuple[str, str]]:
    """References in structured fields only; prose/code mentions are not dependencies."""
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else key
            if key == "item" and isinstance(child, str) and child in current:
                yield child_path, current[child]
            elif key not in {"text", "body", "code", "description", "instructions", "content"}:
                yield from _references(child, current, child_path)
    elif isinstance(value, list):
        for number, child in enumerate(value):
            yield from _references(child, current, f"{path}[{number}]")
    elif isinstance(value, str) and _REFERENCE.fullmatch(value):
        yield path, value
