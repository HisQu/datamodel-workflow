"""`builtin:merge_corpus_import@1` with proposed rules beside the import ("Improve the
segmentation"; the orchestrator, 14 Dec): the person's "merge" merges the rules first and
then the import, both or neither as far as the two collections allow, and says exactly which
is done when the second fails. Who may merge is module A's answer, never this step's own.
Fictional users and change sets only."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.content.public.versioning import ChangeSetKeep, RunChangeSet
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId, ThreadId, UserId
from dmw.threads.services.tool_turns import corpus_import_merges
from dmw.threads.services.tool_turns.corpus_import_merges import CorpusImportMerges
from tests.threads.curation_support import FakeCuration

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.protocol.tool_turns import ToolValue
    from dmw.threads.services.thread_log.log import ThreadLog

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
PERSON = UserId.generate()
IMPORT = ChangeSetId.generate()
RULES = ChangeSetId.generate()
EARLIER = ChangeSetId.generate()
"""The Run's first conversion of the same upload, into the same corpus."""
DISCUSSED = ChangeSetId.generate()
OTHER_CORPUS = ChangeSetId.generate()
CORPUS = CollectionId.generate()
THREAD = ThreadId.generate()
HEAD = "a" * 40


@dataclass
class _Content:
    """The two collections' merges, as module B answers them; records what it merged."""

    import_refusal: ErrorCode | None = None
    merged: list[str] = field(default_factory=list)
    run_proposals: tuple[RunChangeSet, ...] = ()
    scrapped: list[ChangeSetId] = field(default_factory=list)

    async def corpus_change_set(self, change_set_id: ChangeSetId) -> tuple[None, object]:
        if change_set_id == RULES:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "Not a corpus change set.")
        other = change_set_id == OTHER_CORPUS
        return None, SimpleNamespace(
            project_id=PROJECT, collection_id=CollectionId.generate() if other else CORPUS
        )

    async def change_sets_of_runs(self, thread_ids: list[ThreadId]) -> tuple[RunChangeSet, ...]:
        assert thread_ids == [THREAD]
        return self.run_proposals

    async def scrap(self, change_set_id: ChangeSetId, **_: object) -> None:
        self.scrapped.append(change_set_id)

    async def merge(self, change_set_id: ChangeSetId, **_: object) -> None:
        assert change_set_id == IMPORT
        if self.import_refusal is not None:
            raise DmwError(self.import_refusal, "Refused by the fictional corpus.")
        self.merged.append("import")

    async def project_change_set(self, change_set_id: ChangeSetId) -> tuple[None, object]:
        assert change_set_id == RULES
        return None, SimpleNamespace(project_id=PROJECT)

    async def touched_items(self, change_set_id: ChangeSetId) -> tuple[()]:
        assert change_set_id == RULES
        return ()

    async def merge_rules(self, change_set_id: ChangeSetId, *, reason: str, **_: object) -> None:
        assert change_set_id == RULES
        if not reason.strip():  # as module B's review merge (reviews.py)
            raise DmwError(ErrorCode.INVALID_VALUE, "Merging needs a reason.")
        self.merged.append("rules")


def _merges(content: _Content, curation: FakeCuration) -> CorpusImportMerges:
    module = SimpleNamespace(
        corpus_change_sets=SimpleNamespace(
            corpus_change_set=content.corpus_change_set, merge=content.merge, scrap=content.scrap
        ),
        run_proposal_erasure=SimpleNamespace(change_sets_of_runs=content.change_sets_of_runs),
        project_change_sets=SimpleNamespace(
            touched_items=content.touched_items, project_change_set=content.project_change_set
        ),
        reviews=SimpleNamespace(merge=content.merge_rules),
    )
    # The answer is read through `authorizing_answer`, which `_run` stands in for.
    return CorpusImportMerges(
        cast("ContentModule", module),
        cast("ThreadsStorage", None),
        cast("ThreadLog", None),
        curation,
    )


def _change_set(change_set_id: ChangeSetId, collection: str) -> SimpleNamespace:
    value = {"change_set_id": str(change_set_id), "head": HEAD, "collection": collection}
    return SimpleNamespace(value=value)


async def _run(
    monkeypatch: pytest.MonkeyPatch,
    content: _Content,
    curation: FakeCuration,
    comment: str | None = "The § articles are right now.",
) -> dict[str, ToolValue]:
    answer = SimpleNamespace(
        answer=SimpleNamespace(choice="merge", comment=comment),
        author=SimpleNamespace(user_id=str(PERSON)),
    )

    async def answered(*_: object) -> SimpleNamespace:
        return answer

    monkeypatch.setattr(corpus_import_merges, "authorizing_answer", answered)
    request = SimpleNamespace(
        run=SimpleNamespace(
            inputs={
                "import": _change_set(IMPORT, "corpus"),
                "rules": _change_set(RULES, "project_content"),
            }
        )
    )
    turn = SimpleNamespace(project_id=PROJECT, thread_id=THREAD)
    return await _merges(content, curation).run(
        cast("TurnRecord", turn), cast("ToolTurnRequestedPayload", request)
    )


def _said(outputs: dict[str, ToolValue]) -> object:
    return outputs["merged"].value


async def test_a_person_who_may_merge_both_merges_the_rules_then_the_import(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    content = _Content()

    outputs = await _run(monkeypatch, content, FakeCuration(curators={PERSON}))

    assert content.merged == ["rules", "import"]
    assert _said(outputs) == "merged"


async def test_an_answer_without_a_comment_still_merges_the_rules_and_the_import(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A review merge needs a reason; a person who chose "merge" and wrote nothing gave one
    by choosing (walk dmw-sandbox-improve-segmentation-4ff9b3cf-7306)."""
    content = _Content()

    outputs = await _run(monkeypatch, content, FakeCuration(curators={PERSON}), comment=None)

    assert content.merged == ["rules", "import"]
    assert _said(outputs) == "merged"


def _proposed(change_set_id: ChangeSetId, *keeps: ChangeSetKeep) -> RunChangeSet:
    return RunChangeSet(str(change_set_id), "open", "proposed", (ChangeSetKeep.STATE, *keeps))


async def test_the_merge_withdraws_only_this_runs_earlier_import_into_the_same_corpus(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The first conversion's proposal stays open after the improved import merged (the image
    check of walk 12, N20); people's words, other corpora and the rules are left alone."""
    content = _Content(
        run_proposals=(
            _proposed(IMPORT),
            _proposed(EARLIER),
            _proposed(DISCUSSED, ChangeSetKeep.DISCUSSED),
            _proposed(OTHER_CORPUS),
            _proposed(RULES),
        )
    )

    await _run(monkeypatch, content, FakeCuration(curators={PERSON}))

    assert content.merged == ["rules", "import"]
    assert content.scrapped == [EARLIER]


async def test_a_person_who_may_not_merge_alone_merges_neither_and_the_run_waits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    content = _Content()

    outputs = await _run(monkeypatch, content, FakeCuration())

    assert content.merged == []
    assert _said(outputs) == "waiting_for_curator"


async def test_an_import_refused_after_the_rules_merged_says_the_rules_are_merged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    content = _Content(import_refusal=ErrorCode.REVIEW_ACKNOWLEDGEMENT_REQUIRED)

    outputs = await _run(monkeypatch, content, FakeCuration(curators={PERSON}))

    assert content.merged == ["rules"]
    assert _said(outputs) == "rules_merged_import_waiting"


async def test_an_import_that_fails_after_the_rules_merged_fails_naming_what_is_done(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    content = _Content(import_refusal=ErrorCode.CONTENT_LIMIT_EXCEEDED)

    with pytest.raises(DmwError) as failed:
        await _run(monkeypatch, content, FakeCuration(curators={PERSON}))

    assert content.merged == ["rules"]
    assert failed.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert failed.value.message.startswith("The rules are merged; the import is not:")
    assert failed.value.details["rules_merged"] is True
