"""Spec: the ontology loop's draft pull request (M6; Johannes, 3 Dec: "Draft PR now"). After a
curator asked to merge a change set in the review step, `propose_upstream_change@1` proposes
its change to the pinned modules' upstream repository as that curator, only if module A says
afresh that they hold `make_release` (reused, built provisionally). The branch is cut from the
commit the modules were imported from; a file the followed branch changed since is shown
first on the Run; the Run records the pull request. Modules A and B stand in here; all names
are fictional."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, ThreadId, UserId
from dmw.threads import DraftPullRequest, OpenedDraftPullRequest
from dmw.threads.domain.entries import UserAuthor
from dmw.threads.preparation.step_catalogue.upstream_proposal_catalogue import (
    upstream_proposal_status,
)
from dmw.threads.services.tool_turns import upstream_proposal_effects
from dmw.threads.services.tool_turns.upstream_proposal_effects import UpstreamProposalEffects
from tests.threads.support import FakeRunPermissions

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import PreparedUpstreamChange
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.services.thread_log.log import ThreadLog

CURATOR: Final = UserId.generate()
CHANGE_SET: Final = ChangeSetId.generate()
IMPORTED: Final = "1" * 40
REVIEWED_HEAD: Final = "2" * 40


def _prepared(*, moved: bool = False) -> PreparedUpstreamChange:
    return cast(
        "PreparedUpstreamChange",
        SimpleNamespace(
            repository="https://github.com/fictional-org/ontology",
            base_branch="main",
            base_commit=IMPORTED,
            branch=f"dmw/change-set-{CHANGE_SET}",
            files=(SimpleNamespace(path="src/onto.ttl", content=b"ex:A a ex:B .\n"),),
            title="DMW: Benefice mentions",
            body="Competency questions: CQ-17",
            moved_paths=("src/onto.ttl",) if moved else (),
        ),
    )


@dataclass
class FakeProposals:
    prepared: PreparedUpstreamChange | None
    asked: list[dict[str, object]] = field(default_factory=list)

    async def prepare(self, **parts: object) -> PreparedUpstreamChange | None:
        self.asked.append(parts)
        return self.prepared


@dataclass
class FakePullRequests:
    base_rewritten: bool = False
    drafts: list[DraftPullRequest] = field(default_factory=list)

    async def open_draft_pull_request(self, draft: DraftPullRequest) -> OpenedDraftPullRequest:
        self.drafts.append(draft)
        return OpenedDraftPullRequest(
            number=5,
            url="https://github.invalid/fictional-org/ontology/pull/5",
            branch=draft.branch,
            commit="c" * 40,
            already_open=False,
            base_rewritten=self.base_rewritten,
        )


async def _run(
    monkeypatch: pytest.MonkeyPatch,
    *,
    curator: UserId = CURATOR,
    prepared: PreparedUpstreamChange | None,
    base_rewritten: bool = False,
) -> tuple[str, FakeProposals, FakePullRequests]:
    turn = SimpleNamespace(thread_id=ThreadId.generate(), project_id=ProjectId.generate())

    async def reviewed_merge(*_args: object, input_name: str) -> SimpleNamespace:
        assert input_name == "change_set"
        return SimpleNamespace(
            author=UserAuthor(kind="user", user_id=str(curator)),
            change_set=SimpleNamespace(head=REVIEWED_HEAD),
            change_set_id=CHANGE_SET,
        )

    monkeypatch.setattr(upstream_proposal_effects, "reviewed_merge", reviewed_merge)
    proposals, pull_requests = FakeProposals(prepared), FakePullRequests(base_rewritten)
    effects = UpstreamProposalEffects(
        cast("ThreadsStorage", SimpleNamespace()),
        cast("ThreadLog", SimpleNamespace()),
        cast("ContentModule", SimpleNamespace(upstream_proposals=proposals)),
        FakeRunPermissions({CURATOR}),
        pull_requests,
    )
    outputs = await effects.run(
        cast("TurnRecord", turn), cast("ToolTurnRequestedPayload", SimpleNamespace())
    )
    return str(outputs["pull_request"].value), proposals, pull_requests


@pytest.mark.asyncio
async def test_the_reviewed_change_goes_upstream_cut_from_the_imported_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text, proposals, pull_requests = await _run(monkeypatch, prepared=_prepared())

    (asked,) = proposals.asked
    assert asked["reviewed_head"] == REVIEWED_HEAD, "exactly the head the curator reviewed"
    assert asked["person"] == CURATOR
    (draft,) = pull_requests.drafts
    assert draft.base_commit == IMPORTED
    assert (draft.repository, draft.base_branch) == (
        "https://github.com/fictional-org/ontology",
        "main",
    ), "the address as imported, which module A resolves on its own host"
    assert str(CHANGE_SET) in draft.commit_message
    assert "https://github.invalid/fictional-org/ontology/pull/5" in text
    assert upstream_proposal_status(text) == "draft opened"


@pytest.mark.asyncio
async def test_a_file_the_branch_changed_since_the_import_is_shown_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text, _, pull_requests = await _run(monkeypatch, prepared=_prepared(moved=True))

    assert upstream_proposal_status(text) == "moved since import"
    assert "`src/onto.ttl`" in text.splitlines()[0]
    assert pull_requests.drafts[0].base_commit == IMPORTED, "never written on the moved head"


@pytest.mark.asyncio
async def test_a_base_rewritten_during_the_write_is_shown_before_anything_else(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text, _, _ = await _run(monkeypatch, prepared=_prepared(moved=True), base_rewritten=True)

    assert upstream_proposal_status(text) == "base rewritten"
    assert IMPORTED[:12] in text.splitlines()[0]


@pytest.mark.asyncio
async def test_a_curator_without_make_release_proposes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(DmwError) as refused:
        await _run(monkeypatch, curator=UserId.generate(), prepared=_prepared())

    assert refused.value.code is ErrorCode.PERMISSION_DENIED


@pytest.mark.asyncio
async def test_a_change_set_without_a_pinned_file_change_writes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text, _, pull_requests = await _run(monkeypatch, prepared=None)

    assert upstream_proposal_status(text) == "nothing upstream"
    assert not pull_requests.drafts
