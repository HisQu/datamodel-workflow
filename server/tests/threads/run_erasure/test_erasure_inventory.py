"""Spec (F158 part 3, its owner's decisions of 3 Nov, 23:56, for removing a Run in the app):
what keeps Runs from their erasure is one typed vocabulary the screen can name; the summary
counts what would go and what keeps it, by kind, and stays out of the digest, so a list that
nothing keeps confirms by the same digest as before the vocabulary was typed. Pure."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from dmw.threads.run_erasure.inventory import ErasureInventory, ErasureSummary
from dmw.threads.run_erasure.operation import ErasureKeptKind

FIXED: Final = ErasureInventory(
    project_id="01920000-0000-7000-8000-000000000001",
    roots=("01920000-0000-7000-8000-0000000000a1",),
    sub_runs=("01920000-0000-7000-8000-0000000000b1", "01920000-0000-7000-8000-0000000000b2"),
    missing=(),
    batches=("01920000-0000-7000-8000-0000000000c1",),
    records={"threads_entries": 7, "threads_turns": 2},
    results=("fictional-result-1", "fictional-result-2", "fictional-result-3"),
)
DIGEST_BEFORE_TYPING: Final = (
    "sha256-jcs:f3e1dc48442504020d639bf27b2ba7e94db7fc9688e20e45dbe9db2b08db56c7"
)
"""`FIXED.digest` at 64e6e6d10, whose erasure is 807db0e0e's, before the kinds were typed."""


def test_a_list_nothing_keeps_confirms_by_the_same_digest_as_before() -> None:
    assert FIXED.erasable
    assert FIXED.digest == DIGEST_BEFORE_TYPING


def test_the_summary_counts_by_kind_and_stays_out_of_the_digest() -> None:
    kept = replace(
        FIXED,
        kept={
            ErasureKeptKind.FORKS: ("01920000-0000-7000-8000-0000000000d1",),
            ErasureKeptKind.NAMED_ELSEWHERE: (
                "threads_items/fictional-1",
                "threads_items/fictional-2",
            ),
        },
    )

    assert kept.summary == ErasureSummary(
        runs=3,
        batches=1,
        results=3,
        proposals=0,
        kept={ErasureKeptKind.FORKS: 1, ErasureKeptKind.NAMED_ELSEWHERE: 2},
    )
    assert FIXED.summary.kept == {}
    assert "summary" not in kept.as_json()
    assert kept.as_json()["kept"] == {
        "forks": ["01920000-0000-7000-8000-0000000000d1"],
        "named_elsewhere": ["threads_items/fictional-1", "threads_items/fictional-2"],
    }
    assert not kept.erasable


def test_the_runs_own_scrapped_proposals_are_confirmed_with_the_list() -> None:
    """Assignment of 4 Nov 08:06: a Run's own scrapped change sets go with it, so a person
    confirms them by the digest, and the summary counts them."""
    with_proposal = replace(FIXED, proposals=("01920000-0000-7000-8000-0000000000e1",))

    assert with_proposal.as_json()["proposals"] == ["01920000-0000-7000-8000-0000000000e1"]
    assert with_proposal.digest != FIXED.digest
    assert with_proposal.summary.proposals == 1
    assert with_proposal.erasable
