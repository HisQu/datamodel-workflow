"""Spec: the library's history moves the DMW terms to the version without foreign declarations
as a reviewed change set that acknowledges exactly the uses its upgrade's conflict check found:
the process ontology's uses of terms the DMW terms no longer declare (change_set_replay.py
`_merge`; package library-upgrade, 10 Dec 2026). Its replay merges on that review; one more
use, such as an item that uses such a term since, stops the load for a curator. No server: the
replay reads its review through the stand-in client of tests/seeding/test_replay_conflicts.py.
"""

from __future__ import annotations

from typing import Final

import pyoxigraph
import pytest

from dmw.kernel.released_ontologies import released_ontology
from dmw.seeding import read_process_seed
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.saved_runs import RecordedConflict, ReplayedChangeSet
from tests.api.library_extraction import LIBRARY
from tests.seeding.test_replay_conflicts import _merge, _StandIn, review_of

TERMS: Final = "01a1812f-c444-7725-a8a7-438b197b8c67"
PROCESS_ONTOLOGY: Final = "01a1812f-c444-7725-a8a7-438a45f48f07"
_OTHER_USER: Final = "01a00000-0000-7000-8000-0000000000e3"


def _terms_record() -> ReplayedChangeSet:
    (record,) = [
        change_set
        for history in read_process_seed(LIBRARY, without_saved_runs=True).history
        for change_set in history.change_sets
        if any(
            item.kind == "ontology_module" and item.item_id == TERMS for item in change_set.items
        )
    ]
    return record


def _iris(release: str, *, subjects_only: bool) -> set[str]:
    """The IRIs the released ontology's triples name: as subjects (what it declares or
    describes), or anywhere (what it uses)."""
    store = pyoxigraph.Store()
    store.load(released_ontology(release).turtle, format=pyoxigraph.RdfFormat.TURTLE)
    return {
        term.value
        for quad in store
        for term in (
            (quad.subject,) if subjects_only else (quad.subject, quad.predicate, quad.object)
        )
        if isinstance(term, pyoxigraph.NamedNode)
    }


def test_the_record_acknowledges_only_process_uses_of_terms_the_vocabulary_left() -> None:
    acknowledged = _terms_record().acknowledged_conflicts

    assert acknowledged, "a restricted, non-empty acknowledgement, never an unrestricted one"
    declared = _iris("dmw-terms", subjects_only=True)
    used = _iris("dmw-process", subjects_only=False)
    for conflict in acknowledged:
        assert conflict.kind == "term_used"
        assert conflict.used_by == PROCESS_ONTOLOGY
        assert conflict.term not in declared
        assert conflict.term in used


def test_its_replay_merges_on_its_own_findings_and_stops_at_one_more() -> None:
    record = _terms_record()
    assert record.acknowledged_conflicts is not None
    found = list(record.acknowledged_conflicts)
    api = _StandIn(review_of(found))

    _merge(api, record, conflicts=len(found))

    assert len(api.merges) == 1
    another = RecordedConflict(kind="term_used", term=found[0].term, used_by=_OTHER_USER)
    stopped = _StandIn(review_of([*found, another]))
    with pytest.raises(SeedingFailedError, match="curator's look"):
        _merge(stopped, record, conflicts=len(found) + 1)
    assert stopped.merges == []
