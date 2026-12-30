"""Spec: reviews.md R-8 and PRV-198: a value kept as a default is the one the picked entry's own
request recorded for that input: no other run's of the step, no parameter's of the same name, none
an entry filled. The Workflow that keeps it still asks for its document. Fictional texts."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.services.process.workflow_preparation import PrepareIntent
from dmw.kernel.errors import ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.turn_entries import PlaceholderUse, TurnRequestedPayload
from dmw.threads.protocol.turns import TurnOutcome
from tests.content.process.test_process_fitting import DOCUMENT
from tests.content.process.test_saved_kept_defaults import (
    GIVEN,
    _named,
    _offers,
    _refused,
    _save,
    _scales,
    _weighed,
)
from tests.content.process.test_saved_open_inputs import (
    OPTIONAL,
    WRITE,
    _added,
    _answered,
    _marking,
    _ran,
    _stored,
)
from tests.content.process.test_workflow_saving import AUTHOR
from tests.support import at, each
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from dmw.content import ContentModule

pytestmark = pytest.mark.asyncio


async def test_each_run_of_a_step_keeps_its_own_value(content_module: ContentModule) -> None:
    """The step's version is one; the entry is not. Keys are made apart, names too."""
    project = ProjectId.generate()
    weigh = await _scales(content_module, project)
    log = LogBuilder().started(workflow=False)
    first = _weighed(log, weigh, "The first remark", limit=1)
    second = _weighed(log, weigh, "The second remark", limit=2)

    offers = await _offers(content_module, project, log)
    assert _named(offers[first], keepable=True) == {"remark": "The first remark", "limit": 1}
    assert _named(offers[second], keepable=True) == {"remark": "The second remark", "limit": 2}
    for keeps_first in (False, True):
        saved = await _save(
            content_module,
            project,
            log,
            {first: ("remark",) if keeps_first else (), second: ("remark", "limit")},
        )
        stored = each(await _stored(content_module, saved), "declared_inputs")
        assert {str(at(i, "destination")): at(i, "default") for i in stored} == {
            "weigh.remark": "The first remark" if keeps_first else None,
            "weigh_2.remark": "The second remark",
            "weigh_2.limit": 2,
        }
        assert len({at(item, "name") for item in stored}) == len(stored)


async def test_a_failed_attempts_value_is_not_taken(content_module: ContentModule) -> None:
    project = ProjectId.generate()
    weigh = await _scales(content_module, project)
    log = LogBuilder().started(workflow=False)
    _weighed(log, weigh, "The first remark", limit=1, outcome=TurnOutcome.FAILED)
    weighed = _weighed(log, weigh, "The second remark")

    offers = await _offers(content_module, project, log)

    assert {entry: _named(offer, keepable=True) for entry, offer in offers.items()} == {
        weighed: {"remark": "The second remark"}
    }
    error = await _refused(content_module, project, log, weighed, "limit")
    assert error.code is ErrorCode.INVALID_VALUE


@pytest.mark.parametrize("given", ["nothing", "by hand", "by an entry"])
async def test_a_slot_named_as_a_parameter_is_given_what_the_slot_recorded(
    content_module: ContentModule, given: str
) -> None:
    project = ProjectId.generate()
    (write,) = await _added(content_module, project, WRITE)
    weigh = await _scales(content_module, project, "unit", required=False)
    log = LogBuilder().started(workflow=False)
    notes = _answered(log, write)[1] if given == "by an entry" else None
    said = None if given == "nothing" else GIVEN
    weighed = _weighed(log, weigh, said, by=notes, unit="pound")

    offer = (await _offers(content_module, project, log))[weighed]

    if given == "by hand":
        assert _named(offer, keepable=True) == {"unit": GIVEN}
        saved = await _save(content_module, project, log, {weighed: ("unit",)})
        (kept,) = each(await _stored(content_module, saved), "declared_inputs")
        assert (at(kept, "destination"), at(kept, "default")) == ("weigh.unit", GIVEN)
        return
    assert offer.given == ()
    error = await _refused(content_module, project, log, weighed, "unit")
    assert error.code is ErrorCode.INVALID_VALUE


@pytest.mark.parametrize("maker", ["picked", "left out"])
async def test_an_input_an_entry_filled_is_no_value_of_the_person(
    content_module: ContentModule, maker: str
) -> None:
    """Also where the tool or the prompt reads the slot under another name, and where a recording
    logs a value for the slot beside the entry. A reply was given nothing."""
    project = ProjectId.generate()
    (write,) = await _added(content_module, project, WRITE)
    weigh = await _scales(content_module, project)
    mark = await _marking(content_module, project, reads="rules")
    log = LogBuilder().started(workflow=False)
    reply = _ran(log, None, "", log.message("Name the fictional harbours."))
    written, notes = _answered(log, write)
    weighed, marked = _weighed(log, weigh, GIVEN, by=notes), _ran(log, mark)
    use = PlaceholderUse(
        placeholder="rules",
        source="input",
        selector_kind=None,
        selector_version=None,
        references_read=(),
        input_entry=notes,
        reduction_level=0,
    )
    asked = log.entries[marked - 1].payload
    assert isinstance(asked, TurnRequestedPayload)
    used = asked.versions_used.model_copy(update={"placeholders": (use,)})
    log.entries[marked - 1] = log.entries[marked - 1].model_copy(
        update={"payload": asked.model_copy(update={"versions_used": used})}
    )

    offers = await _offers(content_module, project, log)

    beside = [written] if maker == "picked" else []
    for entry, name in ((weighed, "remark"), (marked, "guide"), (reply, "guide")):
        assert offers[entry].given == ()
        error = await _refused(content_module, project, log, entry, name, beside=beside)
        assert error.code is ErrorCode.INVALID_VALUE


async def test_a_workflow_that_keeps_an_optional_value_still_asks_for_its_document(
    content_module: ContentModule,
) -> None:
    project = ProjectId.generate()
    mark = await _marking(content_module, project, OPTIONAL)
    log = LogBuilder().started(workflow=False)
    saved = await _save(content_module, project, log, {_ran(log, mark): ("guide",)})
    change = saved.change_set
    (made,) = (item.new for item in change.diff.items if item.new is not None)
    await content_module.change_sets.merge_change_set(
        change.record.change_set_id, reviewed_head=change.diff.head, actor=AUTHOR, reason="Kept."
    )
    latest = await content_module.project_content.latest_version(project)

    for available in ((DOCUMENT,), ()):
        intent = PrepareIntent(
            version=latest,
            available=available,
            wanted_output=None,
            workflow=VersionRef.parse(str(made)),
            values={},
        )
        (ready,) = (await content_module.process_contracts.prepare(intent)).workflows
        assert ready.readiness.ready is bool(available)
        values = {item.declaration.name: item.value for item in ready.readiness.inputs}
        assert values["guide"] == GIVEN
