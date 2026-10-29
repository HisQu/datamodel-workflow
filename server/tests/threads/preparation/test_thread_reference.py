"""An agent can read any Thread entry it sees by number (SA-07): the turn note names its
Thread and, on a fork, the Thread its first entries come from; `#N` reads entry N of the
session's own path."""

from __future__ import annotations

import pytest

from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.preparation.preamble import thread_reference_line
from tests.threads.log_builder import LogBuilder


def test_the_line_names_the_thread_and_how_to_read_an_entry() -> None:
    log = LogBuilder().started(workflow=False)
    log.message("A fictional question about Sonstwo.")
    line = thread_reference_line(str(log.thread_id), log.entries)
    assert f"This is DMW Thread {log.thread_id}" in line
    assert "`#N`" in line
    assert "continues" not in line


def test_on_a_fork_the_line_names_where_its_first_entries_come_from() -> None:
    parent = LogBuilder().started(workflow=False)
    parent.message("A fictional question.")
    parent.message("A fictional answer.")
    last = parent.entries[-1].number
    fork = LogBuilder(first=last + 1).forked(f"{parent.thread_id}#{last}")
    fork.message("A fictional follow-up.")
    line = thread_reference_line(str(fork.thread_id), [*parent.entries, *fork.entries])
    assert f"This is DMW Thread {fork.thread_id}" in line
    assert f"#1 to #{last} are Thread {parent.thread_id}'s" in line


def test_a_bare_entry_number_names_the_entry_on_the_given_thread() -> None:
    thread = ThreadId.generate()
    other = ThreadId.generate()
    assert ThreadEntryRef.parse_on("#12", thread) == ThreadEntryRef(thread, 12)
    assert ThreadEntryRef.parse_on(f"{other}#3", thread) == ThreadEntryRef(other, 3)
    for invalid in ("#0", "#", "12", "#x"):
        with pytest.raises(DmwError):
            ThreadEntryRef.parse_on(invalid, thread)
