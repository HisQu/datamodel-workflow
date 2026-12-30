"""Spec: checks the engine stopped for a passing reason say nothing about the content (checks.md),
so the DMW library's load asks for them once more, and again at the next start
(process-governance.md, "It installs itself"); a check that can never run gets no second run.
For the seed's `items/` and a version its history records. MongoDB; a fictional library."""

from __future__ import annotations

import itertools
import json
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import ProjectItemKind
from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import read_process_seed
from dmw.seeding.items_history import DefinitionFile, ItemsState, write_recorded_history
from tests.api.test_dmw_library import _installing, _library_seed, _load_outcome, _log_in_headers
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _project_with_reader

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from dmw.kernel.checks import CheckReport, CheckRequest
    from dmw.kernel.config import DmwSettings

QUESTION_ID: Final = "019a0000-0000-7000-8000-0000000000d2"
BUDGET_SECONDS: Final = 60

pytestmark = [
    pytest.mark.mongo_integration,
    pytest.mark.parametrize("recorded", [False, True], ids=["items", "recorded-version"]),
]


class QuestionRuns:
    """The real engine's runs that ask the library's question. The first `out_of_time` of them
    find their budget used: the engine's clock moves on by all of it at each reading."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *, out_of_time: int) -> None:
        self.stopped: list[bool] = []
        original = EmbeddedCheckEngine.run_checks_now

        def run_checks_now(engine: EmbeddedCheckEngine, request: CheckRequest) -> CheckReport:
            questions = request.competency_question_checks
            if not any(question.check_id.startswith(QUESTION_ID) for question in questions):
                return original(engine, request)
            self.stopped.append(len(self.stopped) < out_of_time)
            with monkeypatch.context() as patched:
                if self.stopped[-1]:
                    readings = itertools.count(step=BUDGET_SECONDS)
                    patched.setattr(engine, "_clock", lambda: float(next(readings)))
                return original(engine, request)

        monkeypatch.setattr(EmbeddedCheckEngine, "run_checks_now", run_checks_now)


@pytest.fixture
def settings(tmp_path: Path) -> Iterator[DmwSettings]:
    checks = f"[data.checks]\nworker_processes = false\nmaximum_run_seconds = {BUDGET_SECONDS}\n"
    test_settings = mongo_test_settings(tmp_path, extra_configuration=checks)
    yield test_settings
    release_test_database(test_settings)


def test_a_load_whose_checks_ran_out_of_time_once_runs_them_again_and_installs(
    tmp_path: Path, settings: DmwSettings, monkeypatch: pytest.MonkeyPatch, *, recorded: bool
) -> None:
    runs = QuestionRuns(monkeypatch, out_of_time=1)
    with _installing(settings, tmp_path, _seed(tmp_path, recorded=recorded)) as client:
        _, administrator, _, _ = _project_with_reader(client)
        outcome = _load_outcome(client, administrator)
        assert outcome["state"] == "installed", outcome
        assert runs.stopped[:2] == [True, False]


def test_a_load_whose_checks_run_out_of_time_twice_says_so_and_the_next_start_asks_again(
    tmp_path: Path, settings: DmwSettings, monkeypatch: pytest.MonkeyPatch, *, recorded: bool
) -> None:
    runs = QuestionRuns(monkeypatch, out_of_time=2)
    seed = _seed(tmp_path, recorded=recorded)
    with _installing(settings, tmp_path, seed) as client:
        _, administrator, _, _ = _project_with_reader(client)
        outcome = _load_outcome(client, administrator)
        assert outcome["state"] == "failed", outcome
        assert runs.stopped == [True, True]
        assert "(time_limit_exceeded)" in str(outcome["reason"])
        assert ("The replay of " in str(outcome["reason"])) is recorded
        projects = client.get("/api/projects", headers=administrator).json()
        [library] = [project["id"] for project in projects if project["installation_owned"]]
        listed = f"/api/projects/{library}/content/change-sets?state=open"
        [unmerged] = client.get(listed, headers=administrator).json()
        assert unmerged["change_set_id"] in str(outcome["reason"])

    with _installing(settings, tmp_path, seed) as client:
        assert _load_outcome(client, _log_in_headers(client))["state"] == "installed"
        assert runs.stopped[2] is False


def test_a_check_that_can_never_run_gets_no_second_run(
    tmp_path: Path, settings: DmwSettings, monkeypatch: pytest.MonkeyPatch, *, recorded: bool
) -> None:
    runs = QuestionRuns(monkeypatch, out_of_time=0)
    seed = _seed(tmp_path, recorded=recorded, sparql="ASK {\n")
    with _installing(settings, tmp_path, seed) as client:
        _, administrator, _, _ = _project_with_reader(client)
        outcome = _load_outcome(client, administrator)
        assert outcome["state"] == "failed", outcome
        assert runs.stopped == [False]
        assert "(invalid_query)" in str(outcome["reason"])
        assert ("The replay of " in str(outcome["reason"])) is recorded


def _seed(directory: Path, *, recorded: bool, sparql: str = "ASK {}\n") -> Path:
    """The fictional library with one question; `recorded`: its history holds that version."""
    seed = _library_seed(directory)
    question = {
        "format": "dmw-competency-question/1",
        "item_id": QUESTION_ID,
        "question": "Does the fictional load pass its check?",
        "sparql": sparql,
        "expected_result": {"kind": "boolean", "value": True},
        "example_answer": "True.",
        "inference": "none",
        "tags": [],
    }
    (seed / "items" / "competency-questions").mkdir()
    path = seed / "items" / "competency-questions" / "stopped.json"
    path.write_bytes(readable_json_bytes(question))
    if recorded:
        manifest = json.loads((seed / "seed.json").read_bytes()) | {"history": "history"}
        (seed / "seed.json").write_bytes(readable_json_bytes(manifest))
        version = DefinitionFile(
            QUESTION_ID, ProjectItemKind.COMPETENCY_QUESTION, path.read_bytes()
        )
        assert write_recorded_history(
            read_process_seed(seed), [ItemsState("a release", (version,))]
        )
    return seed
