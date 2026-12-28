"""Spec: reviews.md R-7 (Who): a discussion on a Thread entry also needs the Run itself, to read
and to write; another's Run needs `read_others_runs`, unless the reader started, hosts or wrote
in it (threads.md, what each route needs). To anyone else it answers as if it did not exist.

Three readers of one project: Bea started the Run, Dan sees others' Runs, and Eve, who may
comment as they may, does not. Fictional people and data only."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final, cast

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import AccountRole, Principal, SystemGroup
from dmw.accounts.services.installation import InstallationService
from dmw.api.application import create_app
from dmw.api.mcp.tool_framework import ToolContext
from dmw.api.mcp.tools.change_sets import ReadChangeSet, ReadChangeSetInput
from dmw.api.resources import ApplicationResources
from dmw.content.public.project import CreateItem, OntologyModuleContent
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.kernel.refs import ThreadEntryRef
from tests.api.project_groups import leave_project_group
from tests.api.run_members import Member, start_run, switch_off
from tests.api.threads_setup import SERVER_ORIGIN, build_api_world
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.fictional_ontologies import CORE_TURTLE
from tests.support import FakeMergeRules, FakePins, admit_any_pins, at, each

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    import httpx2 as httpx

    from dmw.threads import ActiveTurn

pytestmark = pytest.mark.mongo_integration

NO_SUCH_ID: Final = "01934f6e-0000-7000-8000-00000000c001"
LISTED_ENTRIES: Final = 3
PNG: Final = b"\x89PNG\r\n\x1a\n" + b"\x01" * 64


class _Discussed:
    """A Run Bea started and a change set saved from it, each with an issue and a comment; Eve
    wrote the issue on the Run while she still saw others' Runs, and no longer does."""

    def __init__(self, client: TestClient) -> None:
        self.world = build_api_world(client)
        self.bea = Member(self.world, "Bea", SystemGroup.CONTRIBUTORS)
        self.dan = Member(self.world, "Dan", SystemGroup.READERS, SystemGroup.CURATORS)
        self.eve = Member(self.world, "Eve", SystemGroup.CONTRIBUTORS)
        self.project = f"/api/projects/{self.world.project_id}"
        self.run = start_run(self.world, self.bea.headers, "Fictional heron notes", None)
        self.entry = f"{self.run}#1"
        self.change_set = self._proposed()
        self.hidden_issue = self.opens(self.eve, "thread_entry", self.entry, "On the Run")
        self.shown_issue = self.opens(self.dan, "change_set", self.change_set, "On the change set")

    def eve_stops_seeing_others_runs(self) -> None:
        switch_off(self.world, SystemGroup.CONTRIBUTORS, "view", "propose")
        switch_off(self.world, SystemGroup.READERS, "view")

    def get(self, reader: Member, path: str, **params: str) -> httpx.Response:
        return self.world.client.get(path, params=params, headers=reader.headers)

    def post(self, writer: Member, path: str, body: dict[str, object]) -> httpx.Response:
        return self.world.client.post(path, json=body, headers=writer.headers)

    def opens(self, writer: Member, kind: str, subject: str, title: str) -> str:
        """The new issue's ID; its first comment repeats its title."""
        opened = self.post(
            writer,
            f"{self.project}/issues",
            {"subject_kind": kind, "subject": subject, "title": title, "body": title},
        )
        assert opened.status_code == 201, opened.text
        return str(at(opened.json(), "issue", "issue_id"))

    def on_entry(self, reader: Member, entry: str) -> httpx.Response:
        return self.get(
            reader, f"{self.project}/discussion", subject_kind="thread_entry", subject=entry
        )

    def resources(self) -> ApplicationResources:
        resources = self.world.client.app_state["application_resources"]
        assert isinstance(resources, ApplicationResources)
        return resources

    def _proposed(self) -> str:
        """A change set saved from the Run's first entry, as a tool turn saves it."""
        content = self.resources().content

        async def propose() -> str:
            view = await content.project_change_sets.propose_change_set(
                project_id=ProjectId.parse(self.world.project_id),
                title="Fictional herons",
                edits=[
                    CreateItem(
                        OntologyModuleContent(
                            kind="ontology_module", name="Herons", turtle=CORE_TURTLE
                        )
                    )
                ],
                actor=UserId.parse(self.bea.user_id),
                origin=ChangeSetOrigin(thread_entries=(ThreadEntryRef.parse(self.entry),)),
                admit_pins=admit_any_pins,
            )
            return str(view.record.change_set_id)

        assert self.world.client.portal is not None
        return self.world.client.portal.call(propose)


@pytest.fixture
def discussed(tmp_path: Path) -> Iterator[_Discussed]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=f"""
        [threads.connector_hub]
        public_origin = "{SERVER_ORIGIN}"
    """,
    )
    content = settings.content.model_copy(
        update={"maximum_listed_discussion_entries": LISTED_ENTRIES}
    )
    try:
        with TestClient(create_app(settings.model_copy(update={"content": content}))) as client:
            yield _Discussed(client)
    finally:
        release_test_database(settings)


def _titles(answer: httpx.Response) -> list[str]:
    """The issues' titles, of a discussion or of the project's list."""
    assert answer.status_code == 200, answer.text
    body = answer.json()
    issues = body if isinstance(body, list) else at(body, "issues")
    return [str(at(issue, "title")) for issue in each(issues)]


def _same_as_missing(
    refused: httpx.Response, missing: httpx.Response, hidden: str, absent: str
) -> None:
    """The answer about the hidden thing is, word for word, the one about nothing at all, but
    for the ID each request has of its own."""
    assert refused.status_code == 404, refused.text
    assert missing.status_code == 404, missing.text
    answers = [json.loads(refused.text.replace(hidden, absent)), missing.json()]
    assert len({answer.pop("request_id") for answer in answers}) == 2
    assert answers[0] == answers[1]


def test_a_run_entrys_discussion_is_read_by_who_reads_the_run(discussed: _Discussed) -> None:
    discussed.eve_stops_seeing_others_runs()
    for reader in (discussed.bea, discussed.dan):
        assert _titles(discussed.on_entry(reader, discussed.entry)) == ["On the Run"]
    _same_as_missing(
        discussed.on_entry(discussed.eve, discussed.entry),
        discussed.on_entry(discussed.eve, f"{NO_SUCH_ID}#1"),
        discussed.run,
        NO_SUCH_ID,
    )


def test_a_reviews_discussion_leaves_out_the_runs_part_alone(discussed: _Discussed) -> None:
    discussed.eve_stops_seeing_others_runs()
    path = f"/api/content/change-sets/{discussed.change_set}/discussion"
    for reader in (discussed.bea, discussed.dan):
        whole = discussed.get(reader, path)
        assert _titles(whole) == ["On the Run", "On the change set"]
        assert len(each(at(whole.json(), "comments"))) == 2
    rest = discussed.get(discussed.eve, path)
    assert _titles(rest) == ["On the change set"]
    assert [at(comment, "body") for comment in each(at(rest.json(), "comments"))] == [
        "On the change set"
    ]
    assert at(rest.json(), "names") == {discussed.dan.user_id: "Dan Fictional"}
    assert discussed.run not in rest.text


def test_an_agent_reads_a_change_sets_discussion_as_its_host_does(discussed: _Discussed) -> None:
    discussed.eve_stops_seeing_others_runs()
    resources = discussed.resources()

    async def titles(host: Member, run: str) -> tuple[list[str], int]:
        context = ToolContext(
            content=resources.content,
            threads=resources.threads,
            loaded=await resources.threads.runner.load(ThreadId.parse(run)),
            active=cast("ActiveTurn", None),  # reading a change set asks nothing of the turn
            principal=Principal(UserId.parse(host.user_id), AccountRole.MEMBER),
            pins=FakePins(),
            merge_rules=FakeMergeRules(),
            settings=resources.threads.settings.mcp_endpoint,
        )
        read = await ReadChangeSet().run(
            context, ReadChangeSetInput(change_set_id=discussed.change_set)
        )
        discussion = at(read.output.model_dump(mode="json"), "discussion")
        total = at(discussion, "comment_total")
        assert isinstance(total, int)
        return [str(at(issue, "title")) for issue in each(at(discussion, "issues"))], total

    portal = discussed.world.client.portal
    assert portal is not None
    eves = start_run(discussed.world, discussed.eve.headers, "Fictional egret notes", None)
    whole = (["On the Run", "On the change set"], 2)
    assert portal.call(titles, discussed.bea, discussed.run) == whole
    assert portal.call(titles, discussed.dan, discussed.run) == whole
    assert portal.call(titles, discussed.eve, eves) == (["On the change set"], 1)


def test_the_projects_issues_hold_only_those_their_reader_reads(discussed: _Discussed) -> None:
    """An issue left out takes no place in the list, which holds `LISTED_ENTRIES` at most."""
    for title in ("Second on the Run", "Third on the Run"):
        discussed.opens(discussed.bea, "thread_entry", discussed.entry, title)
    for title in ("Second on the change set", "Third on the change set", "Fourth"):
        discussed.opens(discussed.dan, "change_set", discussed.change_set, title)
    discussed.eve_stops_seeing_others_runs()
    oldest = ["On the Run", "On the change set", "Second on the Run"]
    path = f"{discussed.project}/issues"
    for reader in (discussed.bea, discussed.dan):
        assert _titles(discussed.get(reader, path, state="open")) == oldest
    listed = discussed.get(discussed.eve, path, state="open")
    assert _titles(listed) == [
        "On the change set",
        "Second on the change set",
        "Third on the change set",
    ]
    assert discussed.run not in listed.text


def test_only_who_reads_the_run_writes_on_its_entry(discussed: _Discussed) -> None:
    discussed.eve_stops_seeing_others_runs()
    for path, words in (
        (f"{discussed.project}/comments", {"body": "A fictional remark"}),
        (f"{discussed.project}/issues", {"title": "A fictional doubt"}),
    ):
        on_run = {"subject_kind": "thread_entry", "subject": discussed.entry, **words}
        nowhere = {**on_run, "subject": f"{NO_SUCH_ID}#1"}
        _same_as_missing(
            discussed.post(discussed.eve, path, dict(on_run)),
            discussed.post(discussed.eve, path, dict(nowhere)),
            discussed.run,
            NO_SUCH_ID,
        )
        # Eve may comment in the project: only the Run is closed to her.
        elsewhere = {"subject_kind": "change_set", "subject": discussed.change_set, **words}
        assert discussed.post(discussed.eve, path, dict(elsewhere)).status_code == 201
        for writer in (discussed.bea, discussed.dan):
            assert discussed.post(writer, path, dict(on_run)).status_code == 201
    # Nor does a comment on something she reads tell her that the Run's issue exists.
    aside = {"subject_kind": "change_set", "subject": discussed.change_set, "body": "An aside"}
    _same_as_missing(
        discussed.post(
            discussed.eve,
            f"{discussed.project}/comments",
            {**aside, "issue_id": discussed.hidden_issue},
        ),
        discussed.post(
            discussed.eve, f"{discussed.project}/comments", {**aside, "issue_id": NO_SUCH_ID}
        ),
        discussed.hidden_issue,
        NO_SUCH_ID,
    )
    written = discussed.on_entry(discussed.dan, discussed.entry).json()
    assert discussed.eve.user_id not in {
        at(comment, "author")
        for comment in each(at(written, "comments"))
        if at(comment, "body") == "A fictional remark"
    }


def test_only_who_reads_the_run_resolves_and_reopens_its_issue(discussed: _Discussed) -> None:
    discussed.eve_stops_seeing_others_runs()
    issue = f"/api/issues/{discussed.hidden_issue}"
    revision = 1
    for event in ("resolve", "reopen"):
        change: dict[str, object] = {"expected_revision": revision, "reason": "Fictional"}
        _same_as_missing(
            discussed.post(discussed.eve, f"{issue}/{event}", change),
            discussed.post(discussed.eve, f"/api/issues/{NO_SUCH_ID}/{event}", change),
            discussed.hidden_issue,
            NO_SUCH_ID,
        )
        by = discussed.bea if event == "resolve" else discussed.dan
        changed = discussed.post(by, f"{issue}/{event}", change)
        assert changed.status_code == 200, changed.text
        revision += 1


def test_who_left_the_project_finds_no_issue_on_the_run_they_started(
    discussed: _Discussed,
) -> None:
    """Reading a Run needs its project first, whoever started it."""
    change: dict[str, object] = {"expected_revision": 1, "reason": "Fictional"}
    leave_project_group(
        discussed.world.client,
        discussed.world.headers,
        discussed.world.project_id,
        SystemGroup.CONTRIBUTORS,
        discussed.bea.user_id,
    )
    _same_as_missing(
        discussed.post(discussed.bea, f"/api/issues/{discussed.hidden_issue}/resolve", change),
        discussed.post(discussed.bea, f"/api/issues/{NO_SUCH_ID}/resolve", change),
        discussed.hidden_issue,
        NO_SUCH_ID,
    )


def test_a_picture_on_a_run_entrys_issue_is_for_who_reads_the_run(
    discussed: _Discussed, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pictures are added to issues on the installation's DMW project, so the project is it."""

    async def this_project(_: InstallationService) -> ProjectId:
        return ProjectId.parse(discussed.world.project_id)

    monkeypatch.setattr(InstallationService, "dmw_project", this_project)
    client, eve = discussed.world.client, discussed.eve
    pictures = f"/api/problem-reports/{discussed.hidden_issue}/images"
    added = client.post(pictures, content=PNG, headers=eve.headers)
    assert added.status_code == 201, added.text
    image = str(at(added.json(), "image_id"))
    discussed.eve_stops_seeing_others_runs()

    shown = f"/api/issues/{discussed.hidden_issue}/images/{image}"
    for reader in (discussed.bea, discussed.dan):
        assert discussed.get(reader, shown).content == PNG
    _same_as_missing(
        discussed.get(eve, shown),
        discussed.get(eve, f"/api/issues/{NO_SUCH_ID}/images/{image}"),
        discussed.hidden_issue,
        NO_SUCH_ID,
    )
    # Nor does the one who added it add another or take it away.
    nowhere = f"/api/problem-reports/{NO_SUCH_ID}/images"
    _same_as_missing(
        client.post(pictures, content=PNG, headers=eve.headers),
        client.post(nowhere, content=PNG, headers=eve.headers),
        discussed.hidden_issue,
        NO_SUCH_ID,
    )
    _same_as_missing(
        client.delete(f"{pictures}/{image}", headers=eve.headers),
        client.delete(f"{nowhere}/{image}", headers=eve.headers),
        discussed.hidden_issue,
        NO_SUCH_ID,
    )
    assert discussed.get(discussed.dan, shown).content == PNG
