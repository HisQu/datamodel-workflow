"""Tool inputs of kind `source_version`: one exact commit of a hosted source (processes.md
P-6, ADR-0022).

Preparation freezes the commit into a small descriptor: the commit's raw object and root
tree, the selection, the number of tree entries and a digest of their listing. The tool
input holds only that. While the run runs, its connector stages the selected files as a file
set, each checked by its Git blob ID (`file_sets.py`, `tool_runs/2`).
"""

from __future__ import annotations

import base64
import hashlib
from typing import TYPE_CHECKING, Annotated, Final, Literal

from pydantic import Field

from dmw.kernel.json_forms.rfc8785 import jcs_text
from dmw.kernel.reference_texts import GitObjectIdText  # noqa: TC001 - pydantic reads it at runtime
from dmw.threads.frozen_scopes.models import SourceInputModel
from dmw.threads.protocol.values import (
    Sha256Digest,  # noqa: TC001 - pydantic reads it at runtime
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.git_host import SourceVersionTree
    from dmw.kernel.refs import CollectionVersionRef

SOURCE_VERSION_FORMAT: Final = "dmw-source-version/1"


class FrozenSourceVersion(SourceInputModel):
    format: Literal["dmw-source-version/1"] = SOURCE_VERSION_FORMAT
    source: str
    """`<collection id>@<commit>`."""
    commit: GitObjectIdText
    tree: GitObjectIdText
    commit_object: str
    """Base64 of the commit object's body, so the receiver hashes it to the commit ID."""
    paths: tuple[str, ...]
    entry_count: Annotated[int, Field(ge=0)]
    selected_count: Annotated[int, Field(ge=0)]
    selected_bytes: Annotated[int, Field(ge=0)]
    listing_digest: Sha256Digest


class SourceTreeEntry(SourceInputModel):
    path: str
    mode: Literal["100644", "100755", "120000", "160000"]
    blob: GitObjectIdText
    size: Annotated[int, Field(ge=0)]


def listing_line(entry: SourceTreeEntry) -> str:
    """One line of the listing digest: the entry's RFC 8785 form and a line feed."""
    return jcs_text(entry.model_dump(mode="json")) + "\n"


def listing_digest(entries: Sequence[SourceTreeEntry]) -> str:
    """A source version's `listing_digest`: its whole tree's entries in path order, one line
    each (schema/source-inputs/golden.json)."""
    digest = hashlib.sha256()
    for entry in entries:
        digest.update(listing_line(entry).encode("utf-8"))
    return f"sha256:{digest.hexdigest()}"


def _entries(tree: SourceVersionTree) -> tuple[SourceTreeEntry, ...]:
    return tuple(
        SourceTreeEntry(
            path=entry.path,
            mode=entry.mode,  # type: ignore[arg-type] # B's store gives only these four
            blob=str(entry.object_id),
            size=entry.size,
        )
        for entry in tree.entries
    )


async def freeze_source_version(
    content: ContentModule, version: CollectionVersionRef, paths: Sequence[str]
) -> FrozenSourceVersion:
    tree = await content.source_versions.tree(version, paths)
    entries = _entries(tree)
    return FrozenSourceVersion(
        source=str(version),
        commit=str(version.commit),
        tree=str(tree.tree),
        commit_object=base64.b64encode(tree.commit_body).decode("ascii"),
        paths=tuple(paths),
        entry_count=len(entries),
        selected_count=tree.selected_count,
        selected_bytes=tree.selected_bytes,
        listing_digest=listing_digest(entries),
    )
