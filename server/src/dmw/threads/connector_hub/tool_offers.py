"""What a tool turn tells the connector about the tool version it runs (connector-protocol.md):
who wrote and who reviewed it (`provenance`), which the connector shows its owner before the
version first runs there (security review H-1), and, for a tool from a pinned library
version, that version's tool files (`library`), which the owner may approve in one decision
(connector.md TA-2)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final, Protocol, final

from pydantic import ValidationError

from dmw.threads.protocol.tool_turns import ToolFile, ToolLibrary, ToolLibraryTool, ToolProvenance

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.process import ToolRuntime
    from dmw.content.public.services import ItemReview
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef
    from dmw.threads.ports import ParticipantDirectory


class LibraryToolFileView(Protocol):
    @property
    def reference(self) -> VersionRef: ...
    @property
    def name(self) -> str: ...
    @property
    def runtime(self) -> ToolRuntime: ...
    @property
    def text(self) -> str: ...


class ToolLibraryView(Protocol):
    """A pinned library version and its tool files."""

    @property
    def project_id(self) -> ProjectId: ...
    @property
    def version(self) -> CollectionVersionRef: ...
    @property
    def tools(self) -> Sequence[LibraryToolFileView]: ...


class ToolFiles(Protocol):
    """Module B's tool files, by reference."""

    async def tool_file(self, reference: VersionRef) -> bytes: ...

    async def item_review(self, reference: VersionRef) -> ItemReview | None: ...

    async def tool_library(
        self, content_version: CollectionVersionRef, reference: VersionRef
    ) -> ToolLibraryView | None: ...


_KEPT_LIBRARY_OFFERS: Final = 64
"""Library offers kept per content version and tool version, the most recent first out."""


@final
class ToolOffers:
    __slots__ = ("_libraries", "_participants", "_tool_files")

    def __init__(self, tool_files: ToolFiles, participants: ParticipantDirectory) -> None:
        self._tool_files = tool_files
        self._participants = participants
        self._libraries: dict[tuple[str, str], ToolLibrary | None] = {}

    async def provenance(self, reference: VersionRef) -> ToolProvenance:
        review = await self._tool_files.item_review(reference)
        if review is None:
            return ToolProvenance(author=None, reviewers=[])
        names = await self._participants.display_names({review.author, *review.reviewers})
        return ToolProvenance(
            author=names.get(str(review.author), str(review.author)),
            reviewers=[names.get(str(user), str(user)) for user in review.reviewers],
        )

    async def library(
        self, content_version: CollectionVersionRef, reference: VersionRef
    ) -> ToolLibrary | None:
        """The library version the tool comes from, kept per exact content version and tool
        version (both immutable); `None` for a project's own tool, or a library the
        protocol cannot carry, whose tools are then asked one by one."""
        key = (str(content_version), str(reference))
        if key in self._libraries:
            return self._libraries[key]
        found = await self._tool_files.tool_library(content_version, reference)
        library = None if found is None else await self._library_of(found)
        if len(self._libraries) >= _KEPT_LIBRARY_OFFERS:
            del self._libraries[next(iter(self._libraries))]
        self._libraries[key] = library
        return library

    async def _library_of(self, found: ToolLibraryView) -> ToolLibrary | None:
        name = await self._participants.project_name(found.project_id)
        provenances = await asyncio.gather(
            *(self.provenance(tool.reference) for tool in found.tools)
        )
        try:
            return ToolLibrary(
                project_id=str(found.project_id),
                name=name or str(found.project_id),
                version=str(found.version),
                tools=[
                    ToolLibraryTool(
                        tool=ToolFile(
                            ref=str(tool.reference),
                            blob_id=str(tool.reference.version),
                            name=tool.name,
                            file_name=f"{tool.name}{tool.runtime.file_suffix}",
                            text=tool.text,
                        ),
                        provenance=provenance,
                    )
                    for tool, provenance in zip(found.tools, provenances, strict=True)
                ],
            )
        except ValidationError:
            return None
