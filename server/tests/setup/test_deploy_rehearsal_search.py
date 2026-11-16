"""Spec: a deploy rehearsal fails a release whose start leaves people's searches waiting for the
search index (docs/deploy.md D-12; the search guide's SG-8; Johannes, 16 Nov: a search that took
"120 Sekunden" is not usable). On the new stack every search answers at once, while its index is
prepared or after, and the corpus the old stack searched is found within a bound. Bare Python on
`scripts/`, the stacks' answers and clock fictional."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

search: ModuleType = importlib.import_module("deploy_rehearsal_search")
accounts: ModuleType = importlib.import_module("sandbox_runner.accounts")
sandbox: ModuleType = importlib.import_module("sandbox_runner")

ORIGIN: Final = "https://rehearsal.invalid"
PROJECT: Final = "01a00000-0000-7000-8000-000000000001"
CORPUS: Final = "01a00000-0000-7000-8000-000000000002"


class _Clock:
    """The rehearsal's clock: a search takes what the stack's answer says, a pause its length."""

    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def _new_stack(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, answers: list[tuple[float, str, bool]]
) -> Path:
    """A new stack whose searches answer in turn (seconds, index, found); the last repeats."""
    clock = _Clock()
    monkeypatch.setattr(search, "time", clock)
    monkeypatch.setattr(accounts, "session_token", lambda *_: "token")

    def api(_origin: str, method: str, path: str, _body: object, _token: str) -> object:
        assert (method, path.split("?", maxsplit=1)[0]) == ("GET", f"/projects/{PROJECT}/search")
        seconds, index, found = answers.pop(0) if len(answers) > 1 else answers[0]
        clock.now += seconds
        hits = [{"document_key": search.FOUND}] if found else []
        return {"index": index, "hits": hits}

    monkeypatch.setattr(accounts, "api", api)
    ada = {"email": "ada@example.invalid", "name": "Ada", "password": "fictional"}
    (tmp_path / "accounts.json").write_text(
        compact_json_text({"administrator": ada}), encoding="utf-8"
    )
    staged = {"project": PROJECT, "corpus": CORPUS}
    (tmp_path / search.SEARCH_FILE).write_text(compact_json_text(staged), encoding="utf-8")
    return tmp_path


def test_a_start_that_prepares_the_index_while_searches_answer_passes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seed = _new_stack(
        monkeypatch, tmp_path, [(0.2, "preparing", False), (0.2, "preparing", False),
                                (0.2, "ready", True)]
    )  # fmt: skip

    first, ready = search.answered(ORIGIN, seed)

    assert "index preparing" in first
    assert f"index ready, answered in 0.2 s, found {search.FOUND}" in ready


def test_a_search_that_waits_for_the_index_fails_the_rehearsal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The release before SG-8: the first search builds the index inside the request."""
    seed = _new_stack(monkeypatch, tmp_path, [(120.0, "ready", True)])

    with pytest.raises(sandbox.SandboxError, match="must not wait for the index"):
        search.answered(ORIGIN, seed)


def test_an_index_never_prepared_fails_the_rehearsal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Nobody's search prepares it, so a start that never does leaves search unusable."""
    seed = _new_stack(monkeypatch, tmp_path, [(0.2, "preparing", False)])

    with pytest.raises(sandbox.SandboxError, match="did not find within"):
        search.answered(ORIGIN, seed)


def test_an_index_ready_only_after_the_bound_fails_the_rehearsal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Sol r3 R3-2: the search finds, but past READY_SECONDS. Each preparing answer and its
    pause take 5.2 s, so the last one comes before the bound and the find just after it."""
    step = 0.2 + search.POLL_SECONDS
    preparing = int(search.READY_SECONDS // step)
    found_after = search.READY_SECONDS - preparing * step + 1.0  # well within ANSWER_SECONDS
    late = [(0.2, "preparing", False)] * preparing
    seed = _new_stack(monkeypatch, tmp_path, [*late, (found_after, "ready", True)])

    with pytest.raises(sandbox.SandboxError, match="did not find within"):
        search.answered(ORIGIN, seed)


def test_the_old_stack_is_given_a_corpus_and_searched_until_it_finds(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Before the switch: a project, a corpus and its notes, as the API answers them (its
    `CorpusBody` names the corpus `corpus_id`), and a search that finds the note."""
    monkeypatch.setattr(accounts, "session_token", lambda *_: "token")
    calls: list[tuple[str, str]] = []

    def api(_origin: str, method: str, path: str, body: object, _token: str) -> object:
        calls.append((method, path.split("?", maxsplit=1)[0]))
        if path == "/projects":
            return {"id": PROJECT, "name": "Fictional search"}
        if path == f"/projects/{PROJECT}/corpora":
            return {"corpus_id": CORPUS, "project_id": PROJECT, "name": "Fictional notes"}
        if path == f"/corpora/{CORPUS}/imports":
            assert isinstance(body, dict)
            assert set(body) == {"mode", "expected_version", "segmentation", "documents"}
            return {"version": f"{CORPUS}@{'c' * 40}", "created_version": True}
        return {"hits": [{"document_key": search.FOUND}]}  # an old stack answers no `index`

    monkeypatch.setattr(accounts, "api", api)
    ada = {"email": "ada@example.invalid", "name": "Ada", "password": "fictional"}
    (tmp_path / "accounts.json").write_text(
        compact_json_text({"administrator": ada}), encoding="utf-8"
    )

    line = search.stage(ORIGIN, tmp_path)

    assert line.startswith(f"the old stack's search found {search.FOUND}")
    assert calls[-1] == ("GET", f"/projects/{PROJECT}/search")
    assert search.staged(tmp_path)
