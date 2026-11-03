"""The redesigned competency-question Workflows run end to end in a project that pins the library
(`library_project.py`; docs/workflow-design-proposal.md section 0.4, agreed by Johannes on 2 Nov
2026): "Draft the questions" alone, and "Competency questions (new)", which nests it and merges.
The project's data model asks one question already. The root asks the person for the research
intent; the fake agent reads it from the Run (a nested step can't bind its parent's outputs
until E1) and proposes plain-language candidates; the checks run on the change set and on the
bound data model version, the library's consolidation tool runs as shipped on what the checks
reported, and the curator answers the review. Loop L-C: a duplicate candidate is flagged, not
merged. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.checks import CheckKind, CheckStatus
from tests.api.library_extraction import merge_reviewed
from tests.api.threads_setup import ENTRY, accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    as_object,
    call,
    completed,
    finish_agent,
    go_live,
    input_text,
    item_made,
    merge_in_review,
    payload_of,
    requested,
    step_outputs,
)
from tests.e2e.library_project import (
    ABBREVIATION,
    current_connector,
    declared_outputs,
    pinned_project,
    recorded_kinds,
    run_shipped_tool,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.library_project import PinnedProject

pytestmark = pytest.mark.mongo_integration

DRAFT_THE_QUESTIONS: Final = "01a19d9d-f145-73fd-a634-177c6cf5f293"
COMPETENCY_QUESTIONS: Final = "01a19d9d-f145-73fd-a634-177b08d00324"
CONSOLIDATE: Final = "consolidate-competency-questions.py"
ASKED: Final = "019a0000-0000-7000-8000-000000000301"
"""The question the project's data model asks already."""
PERSONS: Final = "Which persons does the register name?"
REWORDED: Final = "Which persons are named in the register?"
BENEFICE: Final = "Which benefice did a cleric ask for?"
REQUEST: Final = "We want to know who the register names and what they asked for."


def test_draft_the_questions_flags_a_repeated_question_and_merges_nothing(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """0.4 and L-C: the agent asks again, word for word, a question the data model has. The
    consolidation names that question, keeps the candidate apart and changes nothing. The
    person confirms the questions; the sub-Workflow has no merge, so it exports the change set
    still open, for the Workflow that nests it to merge (Modelling mode's step 12)."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    asked = _ask_persons(library_world, project)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(DRAFT_THE_QUESTIONS, "Questions about the register's persons")
        go_live(demo, thread)
        change_set = _draft(project, connector, "draft", [PERSONS, BENEFICE])
        consolidated = _consolidate(project, connector, thread, "", tmp_path)
        drafted = step_outputs(demo, thread, "draft")["result"]
        reviewed = answer(
            demo, thread, "review", result=drafted, comment="Both stay apart for now."
        )
        done = completed(demo, thread)

    given = input_text(requested(demo, thread, "turn_requested", "draft"))
    assert ENTRY.splitlines()[0] in given, "the agent reads the entry as written"
    assert ABBREVIATION[1] not in given, "never the text with its abbreviations written out"
    assert asked in given, "and the questions the data model has, each by its version"
    repeated = consolidated.question(PERSONS)
    assert at(repeated, "consolidation") == "same_question"
    assert [at(found, "focus") for found in each(repeated, "findings")] == [asked]
    new = consolidated.question(BENEFICE)
    assert (at(new, "consolidation"), at(new, "check_status")) == ("new", CheckStatus.NOT_CHECKED)
    assert [at(link, "ref") for link in consolidated.matches] == [asked], "the flag links it"
    review = demo.api.review(change_set).review
    assert str(review.head) == at(drafted, "head"), "consolidating changed nothing in it"
    view = demo.get(f"/content/change-sets/{change_set}")
    assert at(view, "change_set", "state") == "open", "Draft the questions merges nothing"
    # A person's answer is its own entry, and its result is the review step's export.
    assert at(payload_of(demo, thread, reviewed)["result"], "change_set_id") == change_set
    texts = [
        str(at(item_made(demo, item), "competency_question", "question"))
        for item in each(view, "items")
    ]
    assert sorted(texts) == sorted([PERSONS, BENEFICE]), "two separate candidates, none merged"
    assert demo.reference(ASKED) == asked, "the data model's question is unchanged"
    assert recorded_kinds(step_outputs(demo, thread, "consolidate")) == declared_outputs(
        DRAFT_THE_QUESTIONS, "consolidate"
    )
    assert at(done, "workflow") == project.library_reference(DRAFT_THE_QUESTIONS)


def test_competency_questions_merges_the_reviewed_questions_as_not_checked(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """0.4, Competency questions: the research intent, the nested Draft the questions, then the
    curators' review and the merge (the review is the one step 0.4's root lacks: the nested
    review only confirms, as Modelling mode merges the questions with the model). The agent
    reads the intent from the Run. A candidate worded like the data model's question is flagged
    as a possible duplicate and never merged into it: the curator keeps both, and the merge
    saves two questions of their own beside it, each in plain language and not checked."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    asked = _ask_persons(library_world, project)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(COMPETENCY_QUESTIONS, "Questions about the register's persons")
        go_live(demo, thread)
        answer(demo, thread, "intent", comment=REQUEST)
        change_set = _draft(
            project, connector, "questions.draft", [REWORDED, BENEFICE], request=REQUEST
        )
        consolidated = _consolidate(project, connector, thread, "questions.", tmp_path)
        drafted = step_outputs(demo, thread, "questions.draft")["result"]
        answer(demo, thread, "questions.review", result=drafted, comment="Both are needed.")
        reason = "Named and asked are two questions."
        # The questions are new, so they check nothing yet: the curator acknowledges that (D-2).
        merge_in_review(
            demo, thread, change_set, reason, step_key="review", unchecked_questions=True
        )
        done = completed(demo, thread)

    worded = consolidated.question(REWORDED)
    assert at(worded, "consolidation") == "possible_duplicate"
    assert asked in [at(found, "focus") for found in each(worded, "findings")]
    view = demo.get(f"/content/change-sets/{change_set}")
    assert at(view, "change_set", "state") == "merged"
    made = [at(item_made(demo, item), "competency_question") for item in each(view, "items")]
    assert sorted(str(at(question, "question")) for question in made) == [BENEFICE, REWORDED]
    assert all(at(question, "expected_result") is None for question in made), "no invented answers"
    assert demo.reference(ASKED) == asked, "the possible duplicate was not merged into it"
    checked = {
        str(at(result, "title")): at(result, "status")
        for result in each(consolidated.proposed, "results")
        if at(result, "kind") == CheckKind.COMPETENCY_QUESTION
    }
    assert (checked[REWORDED], checked[BENEFICE]) == (CheckStatus.NOT_CHECKED,) * 2
    assert recorded_kinds(step_outputs(demo, thread, "merge")) == declared_outputs(
        COMPETENCY_QUESTIONS, "merge"
    )
    assert at(done, "workflow") == project.library_reference(COMPETENCY_QUESTIONS)


def _ask_persons(world: ApiWorld, project: PinnedProject) -> str:
    """The data model asks PERSONS, checked on the project's example; that question's version."""
    question: JsonValue = {
        "kind": "competency_question",
        "question": PERSONS,
        "sparql": f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\n"
        "SELECT ?person WHERE { ?person a ex:Person . }\n",
        "example_answer": "Ortwin Fabelmann",
        "expected_result": {"kind": "at_least_one_solution"},
        "inference": "owl_2_rl",
        "tags": ["persons"],
    }
    edit: JsonValue = {"operation": "create", "item_id": ASKED, "content": question}
    merge_reviewed(world, "Ask which persons the register names", [edit])
    return project.demo.reference(ASKED)


def _draft(
    project: PinnedProject,
    connector: WebSocketTestSession,
    step_key: str,
    questions: list[str],
    *,
    request: str | None = None,
) -> str:
    """The agent step `step_key` reads the Run's first entries as its prompt says, finding
    `request` there if the Run has one, then proposes `questions` in plain language, with no
    query and no expected answer, as one change set; its ID."""
    demo = project.demo
    start = demo.next_start(connector)
    assert at(start, "step_key") == step_key
    accept_turn(connector, start)
    read = call(demo, start, "read_thread_entries", {"entry": "#1", "after": 20})
    texts = [str(at(entry, "text")) for entry in each(read, "entries")]
    if request is not None:
        assert request in texts, "the agent reads the research intent the Run recorded"
    edits: list[JsonValue] = [
        {
            "operation": "create",
            "content": {
                "kind": "competency_question",
                "question": question,
                "sparql": None,
                "example_answer": None,
                "expected_result": None,
                "tags": [],
            },
        }
        for question in questions
    ]
    title = "Questions from the request"
    proposed = call(demo, start, "propose_change_set", {"title": title, "edits": edits})
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, start, "Proposed the questions, each with the entry it rests on.")
    return str(proposed["change_set_id"])


class _Consolidated:
    """What the consolidation step was given and what it wrote."""

    def __init__(
        self, proposed: dict[str, JsonValue], report: dict[str, JsonValue], matches: list[JsonValue]
    ) -> None:
        self.proposed = proposed
        self.report = report
        self.matches = matches

    def question(self, text: str) -> dict[str, JsonValue]:
        results = each(self.report, "results")
        (found,) = (result for result in results if at(result, "title") == text)
        return as_object(found)


def _consolidate(
    project: PinnedProject, connector: WebSocketTestSession, thread: str, prefix: str, folder: Path
) -> _Consolidated:
    """The connector runs the shipped consolidation tool on what the server sent it: the checks
    of the change set's head and of the bound data model version, as those steps recorded
    them."""
    demo = project.demo
    start = demo.next_start(connector)
    assert at(start, "step_key") == f"{prefix}consolidate"
    proposed = as_object(at(step_outputs(demo, thread, f"{prefix}check")["report"], "value"))
    current = as_object(at(step_outputs(demo, thread, f"{prefix}current")["report"], "value"))
    sent = at(start, "tool", "inputs")
    assert (at(sent, "proposed", "value"), at(sent, "current", "value")) == (proposed, current)
    written = run_shipped_tool(connector, start, CONSOLIDATE, folder)
    matches = written["matches"]
    assert isinstance(matches, list)
    return _Consolidated(proposed, as_object(written["report"]), matches)


RUNS: Final = {
    DRAFT_THE_QUESTIONS: test_draft_the_questions_flags_a_repeated_question_and_merges_nothing,
    COMPETENCY_QUESTIONS: test_competency_questions_merges_the_reviewed_questions_as_not_checked,
}
"""Each redesigned question Workflow the tests here run, with the test that runs it."""
