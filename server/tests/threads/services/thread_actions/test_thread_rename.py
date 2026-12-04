"""F68: a Thread can be renamed so its title fits the work, by its host, as one entry in its
log that everyone sees (as an issue tracker's timeline records a changed title). Fictional
people and texts only; the service test runs on the disposable test MongoDB."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.threads.domain.entries import TitleChangedPayload
from dmw.threads.domain.path_view import fold_path
from tests.content.mongo_support import mongo_test_settings
from tests.threads.log_builder import OUTLINE, LogBuilder
from tests.threads.support import threads_settings_toml

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from tests.threads.support import World


def test_a_changed_title_is_the_threads_title_from_then_on() -> None:
    log = LogBuilder().started(workflow=True)
    log.appended(
        TitleChangedPayload(kind="title_changed", title="Sonstwo, second pass", previous_entry=1)
    )

    assert fold_path(log.entries, OUTLINE, first_own_number=1).title == "Sonstwo, second pass"


@pytest.fixture
def threads_settings(tmp_path: Path) -> DmwSettings:
    return mongo_test_settings(tmp_path, extra_configuration=threads_settings_toml())


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_host_renames_the_thread_for_its_list_and_nobody_else_may(world: World) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Update the fictional register",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    last = loaded.view.last_number

    with pytest.raises(DmwError) as not_host:
        await world.threads.hosting.rename(
            thread_id,
            title="Someone else's name",
            expected_last_entry=last,
            actor=UserId.generate(),
        )
    renamed = await world.threads.hosting.rename(
        thread_id, title="  Check Sonstwo's entries  ", expected_last_entry=last, actor=world.host
    )

    assert not_host.value.code is ErrorCode.PERMISSION_DENIED
    assert renamed.payload == TitleChangedPayload(
        kind="title_changed", title="Check Sonstwo's entries", previous_entry=last
    )
    assert (await world.threads.runner.load(thread_id)).view.title == "Check Sonstwo's entries"
    listing = await world.threads.reads.listing(thread_id)
    assert listing is not None
    assert listing.title == "Check Sonstwo's entries"
