"""The library version a tool version comes from, with every tool file it holds
(connector.md TA-2): what a PC owner may approve in one decision on their connector.

A tool turn resolves its tool in the project's content or in a library version the
project pins (PG-5). When it came from a pinned library version, the connector is sent
that version's tool files, so the PC owner sees each one before approving them together.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.tools import ToolRuntime, parse_tool
from dmw.content.project.item_kinds import ITEM_KIND_LAYOUTS, ProjectItemKind, item_location_of_path
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import LibraryVersion, ProjectLibraryService
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef

MAXIMUM_LIBRARY_TOOL_BYTES: Final = 512 * 1024
"""A library version whose tool files are larger in total is not offered as one decision;
each of its tools is then asked on its own. Leaves room in the connector's frame (4 MiB by
default) for the turn's own tool and JSON escaping."""
MAXIMUM_LIBRARY_TOOLS: Final = 200
"""The most tool files one offer lists, as the protocol's `ToolLibrary` allows."""


@dataclass(frozen=True, slots=True)
class LibraryToolFile:
    reference: VersionRef
    name: str
    runtime: ToolRuntime
    text: str


@dataclass(frozen=True, slots=True)
class ToolLibraryVersion:
    """A pinned library version and every tool file it holds, in item ID order."""

    project_id: ProjectId
    version: CollectionVersionRef
    tools: tuple[LibraryToolFile, ...]


async def tool_library_of(
    context: ContentContext,
    libraries: ProjectLibraryService,
    content_version: CollectionVersionRef,
    reference: VersionRef,
) -> ToolLibraryVersion | None:
    """The library version `content_version` pins that holds exactly this tool version;
    `None` for a project's own tool, a tool pinned at another library version, or a
    library whose tool files exceed `MAXIMUM_LIBRARY_TOOL_BYTES` or `MAXIMUM_LIBRARY_TOOLS`
    or do not parse."""
    pins = await libraries.library_versions(content_version)

    def holding() -> tuple[LibraryVersion, tuple[LibraryToolFile, ...]] | None:
        for pin in pins:
            tools = _tool_files(context, pin)
            if any(tool.reference == reference for tool in tools):
                return pin, tools
        return None

    try:
        found = await in_worker_thread(holding)
    except DmwError as error:
        if error.code is not ErrorCode.STORED_CONTENT_INVALID:
            raise
        return None
    if found is None:
        return None
    pin, tools = found
    too_large = sum(len(tool.text.encode()) for tool in tools) > MAXIMUM_LIBRARY_TOOL_BYTES
    if too_large or len(tools) > MAXIMUM_LIBRARY_TOOLS:
        return None
    return ToolLibraryVersion(project_id=pin.project_id, version=pin.version, tools=tools)


def _tool_files(context: ContentContext, pin: LibraryVersion) -> tuple[LibraryToolFile, ...]:
    store = context.open_store(pin.version.collection_id)
    directory = ITEM_KIND_LAYOUTS[ProjectItemKind.TOOL].directory
    located = (
        (item_location_of_path(stored.path), stored)
        for stored in store.list_files(pin.version.commit, directory)
    )
    files: list[LibraryToolFile] = []
    for location, stored in sorted(
        ((location, stored) for location, stored in located if location is not None),
        key=lambda pair: pair[0].item_id.value,
    ):
        content = required_blob(store, stored.blob)
        tool = parse_tool(content).content
        files.append(
            LibraryToolFile(
                reference=VersionRef(item_id=location.item_id, version=stored.blob),
                name=tool.name,
                runtime=tool.runtime,
                text=content.decode(),
            )
        )
    return tuple(files)
