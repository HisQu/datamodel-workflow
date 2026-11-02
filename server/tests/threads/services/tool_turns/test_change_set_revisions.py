"""A tool step's staged revision is committed on the change set it was given, by module B's
one edit path (workflow-design-proposal.md 0.4, "Draft the questions", G-C1): as the host,
on the head the tool read, keyed by turn and output so a recovery after a stop never commits
twice. A change set or head the run was not given is refused, and so is one given by value
rather than from the Thread's log. No merge. Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.process import ValueKind
from dmw.content.public.project import CreateItem, RemoveItem
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, TurnId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.threads.domain.tool_turn_entries import ToolInputUse
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.tool_proposals import ProposedRun, ToolProposals
from tests.threads.tool_turn_log import built_in_tool_request

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.services.tool_turns.tool_uploads import ToolUploads

CHANGE_SET: Final = ChangeSetId.generate()
HEAD: Final = "a" * 40
NEW_HEAD: Final = "b" * 40
TURN: Final = TurnId.generate()
HOST: Final = UserId.generate()
REMOVED: Final = "0192f0e2-1111-7c4d-9b1a-3f5e6d7c8b9a"
QUESTION: Final[dict[str, JsonValue]] = {
    "kind": "competency_question",
    "question": "Which fictional petitions name a canon of Sonstwo?",
    "sparql": None,
    "example_answer": None,
    "expected_result": None,
    "tags": [],
}


PROJECT: Final = ProjectId.generate()


class _ChangeSets:
    def __init__(
        self,
        keyed: SimpleNamespace | None = None,
        *,
        project: ProjectId = PROJECT,
        checked: bool = True,
    ) -> None:
        """`keyed`: the change set record's last keyed commit, `client_key` and `head`;
        `project`: whose change set it is; `checked`: whether its head has a check run."""
        self.keyed = keyed
        self.project = project
        self.checked = checked
        self.commits: list[dict[str, object]] = []
        self.check_runs = 0

    async def project_change_set(self, change_set_id: ChangeSetId) -> tuple[object, object]:
        assert change_set_id == CHANGE_SET
        return SimpleNamespace(last_keyed_commit=self.keyed), SimpleNamespace(
            project_id=self.project
        )

    async def change_set_view(self, change_set_id: ChangeSetId) -> object:
        assert change_set_id == CHANGE_SET
        return SimpleNamespace(
            diff=SimpleNamespace(head=GitObjectId(NEW_HEAD)),
            check_run=object() if self.checked else None,
        )

    async def run_checks(self, change_set_id: ChangeSetId) -> object:
        assert change_set_id == CHANGE_SET
        self.check_runs += 1
        return object()

    async def commit_item_edits(self, change_set_id: ChangeSetId, **commit: object) -> object:
        self.commits.append({"change_set_id": change_set_id, **commit})
        return SimpleNamespace(diff=SimpleNamespace(head=GitObjectId(NEW_HEAD)))


def _proposals(change_sets: _ChangeSets) -> ToolProposals:
    content = cast("ContentModule", SimpleNamespace(project_change_sets=change_sets))
    return ToolProposals(content, cast("ToolUploads", None), None)


def _run(*, head: str = HEAD, from_entry: int | None = 7) -> ProposedRun:
    given: JsonValue = {"change_set_id": str(CHANGE_SET), "head": head}
    request = built_in_tool_request(TURN, step_key="consolidate", based_on_entry=8)
    request = request.model_copy(
        update={
            "run": request.run.model_copy(
                update={
                    "inputs": {
                        "candidates": ToolValue(
                            kind=ValueKind.CHANGE_SET, value=given, digest=tool_value_digest(given)
                        )
                    }
                }
            ),
            "versions_used": request.versions_used.model_copy(
                update={
                    "inputs": (
                        ToolInputUse(
                            input="candidates",
                            source="input",
                            selector_kind=None,
                            selector_version=None,
                            references_read=(),
                            input_entry=from_entry,
                        ),
                    )
                }
            ),
        }
    )
    return ProposedRun(
        project_id=PROJECT,
        host=HOST,
        turn_id=TURN,
        request=request,
        runtime=None,
        input_files={},
    )


def _staged(*edits: JsonValue, change_set: str = str(CHANGE_SET), head: str = HEAD) -> JsonValue:
    return {"change_set_id": change_set, "head": head, "edits": list(edits)}


EDITS: Final[tuple[JsonValue, ...]] = (
    {"operation": "create", "content": QUESTION},
    {"operation": "remove", "kind": "competency_question", "item_id": REMOVED},
)


@pytest.mark.asyncio
async def test_the_staged_edits_are_one_commit_on_the_given_head_as_the_host() -> None:
    change_sets = _ChangeSets()

    result = await _proposals(change_sets).revise(
        _run(), output="consolidated", value=_staged(*EDITS)
    )

    assert (result.change_set_id, result.head) == (str(CHANGE_SET), NEW_HEAD)
    [commit] = change_sets.commits
    assert commit["change_set_id"] == CHANGE_SET
    assert commit["expected_head"] == GitObjectId(HEAD)
    assert commit["actor"] == HOST
    assert commit["client_key"] == f"tool-turn:{TURN}:consolidated"
    edits = commit["edits"]
    assert isinstance(edits, list)
    assert [type(edit) for edit in edits] == [CreateItem, RemoveItem]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("staged", "run"),
    [
        pytest.param(_staged(*EDITS, change_set=str(ChangeSetId.generate())), _run(), id="other"),
        pytest.param(_staged(*EDITS, head=NEW_HEAD), _run(), id="other-head"),
        pytest.param(_staged(*EDITS), _run(from_entry=None), id="given-by-value"),
    ],
)
async def test_a_change_set_the_run_was_not_given_is_refused(
    staged: JsonValue, run: ProposedRun
) -> None:
    change_sets = _ChangeSets()

    with pytest.raises(DmwError) as refused:
        await _proposals(change_sets).revise(run, output="consolidated", value=staged)

    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    assert change_sets.commits == []


@pytest.mark.asyncio
@pytest.mark.parametrize("checked", [True, False], ids=["checked", "stopped-before-checks"])
async def test_a_recovery_finds_its_own_commit_and_commits_nothing(*, checked: bool) -> None:
    """Spec: R1, checks run again on every revision: a stop between the keyed commit and its
    checks leaves the head unchecked, so the recovery runs them (Sol r1 S2)."""
    change_sets = _ChangeSets(
        keyed=SimpleNamespace(
            client_key=f"tool-turn:{TURN}:consolidated", head=GitObjectId(NEW_HEAD)
        ),
        checked=checked,
    )

    result = await _proposals(change_sets).revise(
        _run(), output="consolidated", value=_staged(*EDITS)
    )

    assert result.head == NEW_HEAD
    assert change_sets.commits == []
    assert change_sets.check_runs == (0 if checked else 1)


@pytest.mark.asyncio
async def test_a_change_set_of_another_project_is_refused() -> None:
    """Spec: the agent's rule (a Thread commits only to its own change sets): a change set a
    review answer could name from elsewhere is never written (Sol r1 S4)."""
    change_sets = _ChangeSets(project=ProjectId.generate())

    with pytest.raises(DmwError) as refused:
        await _proposals(change_sets).revise(_run(), output="consolidated", value=_staged(*EDITS))

    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    assert change_sets.commits == []


@pytest.mark.asyncio
async def test_no_edits_keep_the_change_set_at_its_head() -> None:
    change_sets = _ChangeSets()

    result = await _proposals(change_sets).revise(_run(), output="consolidated", value=_staged())

    assert (result.change_set_id, result.head) == (str(CHANGE_SET), HEAD)
    assert change_sets.commits == []
