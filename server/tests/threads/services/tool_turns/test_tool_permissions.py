"""Spec: Sol's round on 5beabbda8, P2-5, and Johannes, 17 Nov 09:07 (IM-DATA-MODEL). A built-in
step that runs under a permission checks it again when it runs, for the person whose answer it
acts on, by what its tool declares (`BUILTIN_TOOL_PERMISSIONS`), the declaration the start and
the answers are admitted by. Module A's refusal comes back as it gave it. Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.threads.preparation.step_catalogue.catalogue import RUN_CHECKS
from dmw.threads.preparation.step_catalogue.ontology_release_catalogue import (
    PUBLISH_ONTOLOGY_RELEASE,
)
from dmw.threads.preparation.step_catalogue.release_catalogue import (
    EXPORT_RELEASE,
    RELEASE_DATASET,
)
from dmw.threads.services.tool_turns.authorizing_answers import require_tool_permission
from tests.threads.support import FakeRunPermissions

if TYPE_CHECKING:
    from dmw.content.public.process import BuiltinToolRef
    from dmw.threads.domain.turn_record import TurnRecord

pytestmark = pytest.mark.asyncio

RELEASER = UserId.generate()
OTHER = UserId.generate()
TURN = cast("TurnRecord", SimpleNamespace(project_id=ProjectId.generate()))


@pytest.mark.parametrize("tool", [RELEASE_DATASET, EXPORT_RELEASE, PUBLISH_ONTOLOGY_RELEASE])
async def test_a_release_step_runs_only_for_a_person_who_may_still_release(
    tool: BuiltinToolRef,
) -> None:
    permissions = FakeRunPermissions({RELEASER})
    await require_tool_permission(permissions, TURN, tool, RELEASER)

    with pytest.raises(DmwError) as refused:
        await require_tool_permission(permissions, TURN, tool, OTHER)
    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert refused.value.details == {
        "action": "make_release",
        "refusal": "missing_permission",
        "remedy": None,
    }
    with pytest.raises(DmwError):
        await require_tool_permission(None, TURN, tool, RELEASER)
    with pytest.raises(DmwError):
        await require_tool_permission(permissions, TURN, tool, None)


async def test_a_step_whose_tool_declares_nothing_runs_without_asking() -> None:
    await require_tool_permission(None, TURN, RUN_CHECKS, None)
