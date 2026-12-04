"""A reference passes only within its own project (security review M-3): item versions,
segments and collection versions of another project read as not found. Fictional content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import SegmentRef
from tests.content.conflicts.test_conflict_check import _merged_base

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef


@pytest.mark.asyncio
async def test_references_pass_in_their_own_project_only(content_module: ContentModule) -> None:
    project, core = await _merged_base(content_module)
    version: CollectionVersionRef = await content_module.project_content.latest_version(project)
    listing = await content_module.project_content.list_items(version, offset=0, limit=10)
    item_version = next(entry.reference for entry in listing.items if entry.item_id == core)
    segment = SegmentRef.parse(f"{item_version}#head")
    guard = content_module.collection_versions.require_in_project

    for reference in (version, item_version, segment):
        await guard(project, reference)
        with pytest.raises(DmwError) as raised:
            await guard(ProjectId.generate(), reference)
        assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
        assert raised.value.details["resource_kind"] == "version_reference"
