"""Spec (ADR-0037, amendment 4): the installation's load of its own library checks the process
graph at the last version its history records, and says at each earlier one that it did not; the
data model, the conflicts and every other change set are checked as ever. A small fictional
library whose second release adds a history of four versions and changes its core. The engine is
real; where a check must stop or fail, its answer is changed. MongoDB; fictional people only."""

from __future__ import annotations

import dataclasses
import json
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import CHANGE_CONTEXT_SOURCE
from dmw.content.services.change_sets.change_sets import ChangeSetService
from dmw.content.services.change_sets.check_result_cache import CheckResultCache
from dmw.kernel.checks import CannotRunReason, CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import DmwApiClient, read_process_seed
from dmw.seeding.change_set_history import ChangeSetHistory, HistorySource, history_bytes
from dmw.seeding.process_seeding import CORE_LAYER as _CORE_LAYER
from dmw.seeding.review_reads import WITHOUT_BLOCKS, nested_value, review_path
from dmw.seeding.saved_run_seeding import replay_history
from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem
from dmw.seeding.seed_export import ItemSelection, export_items
from tests.api.test_dmw_library import (
    _installing,
    _latest,
    _library_seed,
    _load_outcome,
    _log_in_headers,
    _pins,
    _wait_for,
)
from tests.api.test_dmw_library_history import NOTES_ID, _artifact
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _project_with_reader
from tests.fictional_ontologies import CONTRADICTING_EXAMPLES_TURTLE, CORE_TURTLE
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.kernel.checks import CheckEngine, CheckReport, CheckRequest
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ChangeSetId

pytestmark = pytest.mark.mongo_integration

_ID: Final = "019a0000-0000-7000-8000-0000000000"
_MODULE, _QUESTION, _CORE, _COPIES = f"{_ID}e2", f"{_ID}e3", f"{_ID}e4", (f"{_ID}f1", f"{_ID}f2")
_REASONING: Final = ["process:consistency", "process:unsatisfiable_classes"]


def _history(second: str = CORE_TURTLE) -> tuple[ReplayedChangeSet, ...]:
    """Versions 1 and 3 touch the process graph, 2 and 4 (the last) the domain model alone.
    Version 1 also adds two copies of its notes, which its conflict check finds alike."""

    def notes(text: str, *copies: str) -> dict[str, str]:
        return {item: _artifact(item, text).decode() for item in (NOTES_ID, *copies)}

    def module(turtle: str) -> dict[str, str]:
        head = f"# dmw-ontology-module/1\n# item_id: {_MODULE}\n# name: Fictional domain\n"
        return {_MODULE: head + turtle}

    last = module(CORE_TURTLE + "ex:Abbot a owl:Class .\n")
    versions = (notes("First.", *_COPIES), module(second), notes("Second."), last)
    return tuple(
        ReplayedChangeSet(
            recorded_change_set_id=f"{_ID}a{number}",
            title=f"Version {number}",
            merged=True,
            merge_reason="Fictional.",
            items=tuple(
                ReplayedItem(
                    kind="ontology_module" if item_id == _MODULE else "artifact",
                    item_id=item_id,
                    operation="create" if number < 3 else "replace",
                    file=file,
                )
                for item_id, file in files.items()
            ),
        )
        for number, files in enumerate(versions, 1)
    )


def _release(directory: Path, question: str, *history: ReplayedChangeSet) -> Path:
    """A release of the library, whose core asks `question`; with a `history`, in two files and
    an empty third, its `items/` changes the notes once more."""
    seed = _library_seed(directory)
    asked: dict[str, JsonValue] = {"format": "dmw-competency-question/1", "item_id": _QUESTION}
    asked |= {"question": question, "sparql": "ASK {}\n", "example_answer": "True.", "tags": []}
    asked |= {"expected_result": {"kind": "boolean", "value": True}, "inference": "none"}
    asked["graph"] = "process"
    (seed / "items/competency-questions").mkdir(exist_ok=True)
    (seed / "items/competency-questions/loads.json").write_bytes(readable_json_bytes(asked))
    manifest = json.loads((seed / "seed.json").read_bytes())
    core = {"graph": "process", "item_id": _CORE, "release": "dmw-process"}
    manifest["released_modules"] = [core]
    if history:
        manifest["history"] = "history"
        (seed / "history").mkdir()
        source = HistorySource(project="Fictional library", model_version="a" * 40)
        for number, part in enumerate((history[:2], history[2:], ()), 1):
            recorded = ChangeSetHistory(
                format="dmw-change-set-history/1", exported_from=source, change_sets=part
            )
            (seed / f"history/0{number}.json").write_bytes(history_bytes(recorded))
        (seed / "items/artifacts/notes.json").write_bytes(_artifact(NOTES_ID, "Third."))
    (seed / "seed.json").write_bytes(readable_json_bytes(manifest))
    return seed


@pytest.fixture
def settings(tmp_path: Path) -> Iterator[DmwSettings]:
    """One finding listed per conflict check, so version 1's matches are cut off."""
    made = mongo_test_settings(tmp_path)
    content = made.content.model_copy(update={"maximum_listed_conflict_findings": 1})
    yield made.model_copy(update={"content": content})
    release_test_database(made)


@pytest.fixture
def second_release(settings: DmwSettings, tmp_path: Path) -> Path:
    """The library's second release; the first is installed, and a project pins it."""
    first = _release(tmp_path, "Does it load?")
    with _installing(settings, tmp_path, first) as client:
        project, administrator, _, _ = _project_with_reader(client)
        _wait_for(partial(_pins, client, administrator, project))
    return _release(tmp_path, "Does it load again?", *_history())


def _library(client: TestClient) -> tuple[DmwApiClient, str]:
    api = DmwApiClient(TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    return api, next(project.id for project in api.projects() if project.installation_owned)


def _reviews(api: DmwApiClient, project: str, state: str = "merged") -> dict[str, JsonValue]:
    """Each change set's review, by its title without the replay's suffix; the newest of a title."""
    return {
        found.title.split(" (saved run")[0]: api.json(
            "GET", review_path(found.change_set_id), query=WITHOUT_BLOCKS
        )
        for found in reversed(api.change_sets(project, state=state))
    }


def _process_checks(review: JsonValue) -> list[str]:
    results = nested_value(review, "review", "checks", "process", "results")
    return [str(nested_value(r, "check_id")) for r in results] if isinstance(results, list) else []


def _run_ids(review: JsonValue) -> list[JsonValue]:
    run = nested_value(review, "review", "checks", "check_run_id")
    return [run, nested_value(review, "conflict_check", "conflict_check_id")]


def _engine_asked(
    patch: pytest.MonkeyPatch, answer: CheckStatus | CannotRunReason | None = None
) -> list[str]:
    """The change context of every process request the engine gets, whatever became of its report.
    `answer` replaces the first result of those whose change touches the domain module; a reason
    that may pass, of the first of them alone."""
    contexts: list[str] = []
    original = CheckResultCache.run

    async def run(
        cache: CheckResultCache, engine: CheckEngine, request: CheckRequest, *, view: bool = False
    ) -> CheckReport:
        report = await original(cache, engine, request, view=view)
        named = {source.name: source.turtle.decode() for source in request.data}
        contexts.append(context := named.get(CHANGE_CONTEXT_SOURCE, ""))
        asked = sum(f"/items/{_MODULE}/versions/" in earlier for earlier in contexts)
        reason = answer if isinstance(answer, CannotRunReason) else None
        passed = reason is not None and reason.is_transient and asked > 1
        if answer is None or passed or f"/items/{_MODULE}/versions/" not in context:
            return report
        status = CheckStatus.FAILED if reason is None else CheckStatus.CANNOT_RUN
        first = dataclasses.replace(report.results[0], status=status, cannot_run_reason=reason)
        return dataclasses.replace(report, results=(first, *report.results[1:]))

    patch.setattr(CheckResultCache, "run", run)
    return contexts


def test_only_the_last_recorded_version_has_its_process_graph_checked(
    settings: DmwSettings, second_release: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    contexts = _engine_asked(monkeypatch)
    with _installing(settings, tmp_path, second_release) as client:
        assert _load_outcome(client, _log_in_headers(client))["state"] == "installed"
        api, library = _library(client)
        reviews = _reviews(api, library)
        rows = api.json("GET", f"/projects/{library}/reviews", query={"view": "merged"})
        notes = api.item_file(str(api.item_reference(library, NOTES_ID)))

    versions = [reviews[f"Version {number}"] for number in (1, 2, 3, 4)]
    heads = [f"/versions/{nested_value(version, 'review', 'head')}>" for version in versions]
    assert [sum(head in asked for asked in contexts) for head in heads] == [0, 0, 0, 1]
    left_out = ["process:run"]
    assert [_process_checks(version) for version in versions[:3]] == [left_out, [], left_out]
    own = [reviews[f"Seed fictional-library: {name}"] for name in ("module", _CORE_LAYER, "items")]
    assert [_process_checks(whole)[:2] for whole in (versions[3], *own)] == [_REASONING] * 4
    assert nested_value(versions[0], "review", "checks", "process", "engine") == "none"
    for version in versions:
        assert None not in _run_ids(version)
        assert nested_value(version, "review", "checks", "results")
        assert nested_value(version, "review", "checks", "status") == "pass"
        assert nested_value(version, "open_findings", "needs_acknowledgement") is False
    assert notes == _artifact(NOTES_ID, "Third.")
    assert isinstance(rows, list)
    said = {nested_value(r, "head"): nested_value(r, "process_graph_not_checked") for r in rows}
    unread = [said[nested_value(version, "review", "head")] for version in versions]
    assert unread == [True, False, True, False]


def test_an_inconsistent_earlier_version_stops_the_load_there(
    settings: DmwSettings, tmp_path: Path
) -> None:
    history = _history(CORE_TURTLE + CONTRADICTING_EXAMPLES_TURTLE)
    with _installing(settings, tmp_path, _release(tmp_path, "Loads?", *history)) as client:
        _, administrator, _, _ = _project_with_reader(client)
        outcome = _load_outcome(client, administrator)
        assert list(_reviews(*_library(client), "open")) == ["Version 2"]
    assert "fails checks ['consistency']" in str(outcome["reason"])


@pytest.mark.parametrize(
    "answer",
    [CannotRunReason.INVALID_INPUT, CannotRunReason.TIME_LIMIT_EXCEEDED, CheckStatus.FAILED],
)
def test_the_last_versions_process_graph_stops_the_load_only_if_it_cannot_be_checked(
    settings: DmwSettings,
    second_release: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    answer: CheckStatus | CannotRunReason,
) -> None:
    """The last version changes the domain model alone. Stopped by the engine, its process checks
    run once more in the same load, and are not lost by it; a failing one is noted."""
    _engine_asked(monkeypatch, answer)
    with _installing(settings, tmp_path, second_release) as client:
        headers = _log_in_headers(client)
        api, library = _library(client)
        project = next(p.id for p in api.projects() if not p.installation_owned)
        before = _pins(client, headers, project)
        outcome = _load_outcome(client, headers)
        if answer is CannotRunReason.INVALID_INPUT:
            assert (outcome["state"], outcome["project_id"]) == ("failed", None)
            assert "fails checks ['process:consistency (invalid_input)']" in str(outcome["reason"])
            assert list(_reviews(api, library, "open")) == ["Version 4"]
            assert _pins(client, headers, project) == before
            return
        assert outcome["state"] == "installed"
        # A start may bring the library to its process ontology after the load: its latest then.
        latest = partial(_latest, client, headers, library)
        _wait_for(lambda: before != _pins(client, headers, project) == {library: latest()} or None)
        last = _reviews(api, library)["Version 4"]
    assert _process_checks(last)[:2] == _REASONING
    noted = "Its process checks ran on today's process graph" in str(
        nested_value(last, "decisions")
    )
    assert noted is (answer is CheckStatus.FAILED)


def test_a_version_checked_in_full_before_and_stopped_at_its_merge_keeps_its_checks(
    settings: DmwSettings, second_release: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As a load before this selection left it: version 1's process graph checked, the merge
    decided, Git not reached."""
    merge = ChangeSetService.merge_change_set

    async def stopped(
        changes: ChangeSetService, change_set: ChangeSetId, **facts: object
    ) -> object:
        if (await changes.change_set(change_set)).title.startswith("Version 1 "):
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A fictional stop.")
        return await merge(changes, change_set, **facts)  # type: ignore[arg-type]

    with monkeypatch.context() as patch:
        patch.setattr(ChangeSetService, "merge_change_set", stopped)
        load = _installing(settings, tmp_path, second_release, check_every_version=True)
        with load as client:
            assert _load_outcome(client, _log_in_headers(client))["state"] == "failed"
            left = _reviews(*_library(client), "open")["Version 1"]
    with _installing(settings, tmp_path, second_release) as client:
        assert _load_outcome(client, _log_in_headers(client))["state"] == "installed"
        merged = _reviews(*_library(client))["Version 1"]

    assert _run_ids(merged) == _run_ids(left)
    assert _process_checks(merged)[:2] == _REASONING
    assert str(nested_value(merged, "decisions")).count("'decision_id'") == 1


def test_an_omitted_version_exports_with_its_history_and_its_merge_graph_says_so(
    settings: DmwSettings, second_release: Path, tmp_path: Path
) -> None:
    """The conflict check of version 1 counts three matches and lists one, and none needed an
    acknowledgement. Its export loads as any seed's: with the checks each version touches."""
    exported, elsewhere = tmp_path / "another-library", tmp_path / "elsewhere"
    with _installing(settings, tmp_path, second_release) as client:
        headers = _log_in_headers(client)
        assert _load_outcome(client, headers)["state"] == "installed"
        api, library = _library(client)
        version = _reviews(api, library)["Version 1"]
        assert nested_value(version, "conflict_check", "counts", "check") == 3
        chosen = ItemSelection.parse(",".join(f"id:{i}" for i in (NOTES_ID, *_COPIES)))
        name = "DMW library"
        export_items(
            api, project_name=name, selection=chosen, seed_directory=exported, with_history=True
        )
        change_set = nested_value(version, "review", "change_set", "change_set_id")
        accept = {**headers, "Accept": "application/n-quads"}
        graph = client.get(f"/id/change-sets/{change_set}", headers=accept).text

    (said,) = [line for line in graph.splitlines() if '"process:run"' in line]
    process = "https://w3id.org/hisqu/dmw/process#"
    outcome = f"{said.split()[0]} <{process}checkOutcome> <{process}CheckNotChecked> "
    assert outcome in graph
    (history,) = read_process_seed(exported).history
    elsewhere.mkdir()
    with running_application(elsewhere) as client:
        api = DmwApiClient(TestClientTransport(client))
        api.log_in(CURATOR_EMAIL, PASSWORD)
        project = api.create_project("Fictional reload").id
        replay_history(api, project, history)
        loaded = _reviews(api, project)
        assert [_process_checks(loaded[f"Version {n}"])[:2] for n in (1, 3)] == [_REASONING] * 2
        notes = api.item_file(str(api.item_reference(project, NOTES_ID)))
    assert notes == _artifact(NOTES_ID, "Third.")
