"""M4: D reads a Run's draft output by the entry that holds it, as the review shows it."""

from __future__ import annotations

from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.domain.entries import CorrectionBase, ThreadEntry
from dmw.threads.knowledge_recording.service import held_instance_data
from tests.threads.log_builder import LogBuilder
from tests.threads.services.turns.test_fork_point_binding import _instance_data, _reviewed


def test_a_correction_fork_serves_the_result_it_reviews_from_its_first_entry() -> None:
    # Spec: F-1 (WD-1+3): a correction fork's review takes the fork point's result, frozen in
    # the fork's first entry; its review step names that entry, so D serves the set it holds.
    parent = LogBuilder().started(workflow=False)
    reviewed = _reviewed(parent, "Ada")
    correction = VersionRef(item_id=ItemId.generate(), version=GitObjectId("e" * 40))
    point = f"{parent.thread_id}#{reviewed}"
    fork = LogBuilder(first=reviewed + 1).forked(point, workflow=correction)
    stored = fork.entries[0].model_dump(mode="json")
    stored["payload"]["correction_base"] = CorrectionBase(
        result_ref=f"{point}/r1", output=_instance_data("Adelheid")
    ).model_dump(mode="json")
    origin = ThreadEntry.model_validate(stored)

    assert held_instance_data(origin.payload) == _instance_data("Adelheid")
    assert held_instance_data(parent.entries[-1].payload) == _instance_data("Ada")
    # A fork that corrects nothing holds no instance data of its own.
    assert held_instance_data(fork.entries[0].payload) is None
