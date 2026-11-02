"""Spec: V14, ADR-0037 D8 and Johannes's decisions of 28 Oct, evening: the publish step of
"Release an ontology module" acts as the person who confirmed the documentation in the review
step, after module A says afresh that they may make releases, with exactly the page they
confirmed. A dry run gives the files and the pull request's text as the step's output and
writes nothing; otherwise module A opens a draft pull request. Module B and A stand in here;
everything is fictional."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.process import ValueKind
from dmw.content.public.project import PublicationTarget, ReleaseArtefact, ReleaseFile
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.threads import ReleasePullRequest
from dmw.threads.domain.entries import UserAuthor
from dmw.threads.domain.turn_entries import ToolValueOutput
from dmw.threads.services.tool_turns import ontology_release_effects
from dmw.threads.services.tool_turns.ontology_release_effects import OntologyReleaseEffects

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import PreparedRelease
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.services.thread_log.log import ThreadLog

RELEASER: Final = UserId.generate()
PAGE: Final = "<html>Fictional ontology</html>"
PAGE_ENTRY: Final = 7
MODULE_REF: Final = "01a1838a-0000-7000-8000-000000000001@" + "a" * 40
TARGET_REF: Final = "01a1838a-0000-7000-8000-000000000002@" + "b" * 40
BOUND_VERSION: Final = "01a1838a-0000-7000-8000-000000000003@" + "d" * 40
PARENT: Final = ThreadId.generate()


@dataclass
class FakeReleases:
    """Module B's `ontology_releases`, recording what it was asked."""

    dry_run: bool
    asked: list[dict[str, object]] = field(default_factory=list)

    async def prepare(self, **parts: object) -> PreparedRelease:
        self.asked.append(parts)
        target = PublicationTarget(
            repository="fictional-org/site",
            base_branch="main",
            branch="release/{version}",
            dry_run=self.dry_run,
            files={ReleaseArtefact.DOCUMENTATION: ("index.html",)},
        )
        return cast(
            "PreparedRelease",
            SimpleNamespace(
                target=target,
                branch="release/2.1.0",
                files=(
                    ReleaseFile(
                        "index.html",
                        ReleaseArtefact.DOCUMENTATION,
                        cast("bytes", parts["documentation"]),
                    ),
                ),
                title="Release Fictional ontology 2.1.0",
                body="| `index.html` | documentation |",
            ),
        )


@dataclass
class FakePublisher:
    opened: list[str] = field(default_factory=list)

    async def open_draft_pull_request(
        self, release: PreparedRelease, *, commit_message: str
    ) -> ReleasePullRequest:
        self.opened.append(commit_message)
        return ReleasePullRequest(
            number=24,
            url="https://github.invalid/fictional-org/site/pull/24",
            branch=release.branch,
            commit="c" * 40,
            already_open=False,
        )


@dataclass
class FakePermission:
    releasers: set[UserId]

    async def may_make_release(self, project_id: ProjectId, actor: UserId) -> bool:
        del project_id
        return actor in self.releasers


def _confirmed(user: UserId, page_sha: str) -> SimpleNamespace:
    """The review step's answer: the confirmed page, by whom, and where it was read from."""
    page: JsonValue = {
        "title": "Fictional ontology: documentation",
        "page": {"sha256": page_sha, "size_bytes": len(PAGE)},
    }
    reviewed = SimpleNamespace(from_entry=PAGE_ENTRY)
    return SimpleNamespace(
        answer=SimpleNamespace(
            result=ToolValueOutput(
                output_kind="value",
                value_kind=ValueKind.HTML_PAGE,
                value=page,
                digest=jcs_digest(page),
            )
        ),
        author=UserAuthor(kind="user", user_id=str(user)),
        request=SimpleNamespace(
            response={"kind": "review_output", "input": "documentation"},
            reviewed_input=lambda: reviewed,
        ),
    )


async def _run(
    monkeypatch: pytest.MonkeyPatch,
    *,
    confirmer: UserId = RELEASER,
    dry_run: bool = True,
    kept_sha: str | None = None,
    kept_version: str = BOUND_VERSION,
) -> tuple[str, FakeReleases, FakePublisher]:
    page_sha = "sha256:" + hashlib.sha256(PAGE.encode()).hexdigest()
    found = _confirmed(confirmer, page_sha)
    turn = SimpleNamespace(thread_id=ThreadId.generate(), project_id=ProjectId.generate())

    async def authorizing_answer(*_args: object) -> SimpleNamespace:
        return found

    async def thread(thread_id: ThreadId) -> SimpleNamespace:
        return SimpleNamespace(thread_id=thread_id)

    async def entry_on_path(record: SimpleNamespace, number: int) -> SimpleNamespace:
        # The page was rendered in the Thread this one was forked from.
        assert record.thread_id == turn.thread_id
        return SimpleNamespace(thread_id=str(PARENT), number=number)

    async def find(thread_id: ThreadId, entry: int) -> SimpleNamespace | None:
        listing = SimpleNamespace(sha256=kept_sha or page_sha, content_version=kept_version)
        found_here = thread_id == PARENT and entry == PAGE_ENTRY
        return SimpleNamespace(listing=listing, html=PAGE) if found_here else None

    monkeypatch.setattr(ontology_release_effects, "authorizing_answer", authorizing_answer)
    releases, publisher = FakeReleases(dry_run=dry_run), FakePublisher()
    effects = OntologyReleaseEffects(
        cast(
            "ThreadsStorage",
            SimpleNamespace(
                html_pages=SimpleNamespace(find=find), threads=SimpleNamespace(find=thread)
            ),
        ),
        cast("ThreadLog", SimpleNamespace(entry_on_path=entry_on_path)),
        cast("ContentModule", SimpleNamespace(ontology_releases=releases)),
        FakePermission({RELEASER}),
        publisher,
    )
    inputs = {
        name: SimpleNamespace(value={"ref": ref, "kind": kind, "content": {}})
        for name, ref, kind in (
            ("module", MODULE_REF, "ontology_module"),
            ("target", TARGET_REF, "artifact"),
        )
    }
    request = SimpleNamespace(
        versions_used=SimpleNamespace(content_version=BOUND_VERSION),
        run=SimpleNamespace(inputs=inputs),
    )
    outputs = await effects.run(cast("TurnRecord", turn), cast("ToolTurnRequestedPayload", request))
    assert outputs["publication"].kind is ValueKind.TEXT
    return str(outputs["publication"].value), releases, publisher


@pytest.mark.asyncio
async def test_a_dry_run_gives_the_files_and_text_and_writes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text, releases, publisher = await _run(monkeypatch)

    assert text.startswith("**Dry run**: nothing was written to fictional-org/site.")
    assert "new branch `release/2.1.0`" in text
    assert "| `index.html` | documentation |" in text
    assert not publisher.opened
    (asked,) = releases.asked
    assert asked["documentation"] == PAGE.encode(), "the confirmed page, as it was kept"
    assert (str(asked["module"]), str(asked["target"])) == (MODULE_REF, TARGET_REF)


@pytest.mark.asyncio
async def test_without_dry_run_module_a_opens_a_draft_pull_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text, _, publisher = await _run(monkeypatch, dry_run=False)

    assert text.startswith(
        "Draft pull request #24 is open: https://github.invalid/fictional-org/site/pull/24"
    )
    assert len(publisher.opened) == 1


@pytest.mark.asyncio
async def test_a_confirmer_who_may_not_make_releases_publishes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(DmwError) as refused:
        await _run(monkeypatch, confirmer=UserId.generate(), dry_run=False)

    assert refused.value.code is ErrorCode.PERMISSION_DENIED


@pytest.mark.asyncio
async def test_a_page_that_is_not_the_confirmed_one_publishes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(DmwError) as refused:
        await _run(monkeypatch, kept_sha="sha256:" + "0" * 64)

    assert refused.value.code is ErrorCode.OUTPUT_INVALID


@pytest.mark.asyncio
async def test_a_page_rendered_at_another_model_version_publishes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The Thread's bindings changed while the review waited: the page documents the old model.
    with pytest.raises(DmwError) as refused:
        await _run(monkeypatch, kept_version="01a1838a-0000-7000-8000-000000000003@" + "e" * 40)

    assert refused.value.code is ErrorCode.OUTPUT_INVALID
