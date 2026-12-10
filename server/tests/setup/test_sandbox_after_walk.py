"""A walk's `after` module (scripts/sandbox_runner/walks.py, server/tests/e2e/sandbox_seed.py
`after_walk`): it runs once the walk has ended, reads the still running app as one of the
seed's people, and writes into the walk's results, never the session's credentials. No stack
and no agent: the app's answers are given here. Fictional people only."""

from __future__ import annotations

import importlib
import json
from typing import TYPE_CHECKING, Final

import httpx2
import pytest

from dmw.kernel.json_forms import compact_json_text, readable_json_bytes
from tests.e2e import sandbox_seed

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

    from tests.e2e.sandbox_seed import ApiSession

sandbox_runner: ModuleType = importlib.import_module("sandbox_runner")
walks: ModuleType = importlib.import_module("sandbox_runner.walks")

TOKEN: Final = "fictional-session-token-0123"  # noqa: S105 - a fictional test value
PASSWORD: Final = "Fictional-0a1b2c3d-Walk!"  # noqa: S105 - a fictional test value
SEGMENTS: Final = [{"as": "administrator", "actions": [{"goto": "/threads"}]}]


# Spec: walks.py `after`: a walk names a module of the app's own, which its job runs after it.
def test_a_walk_names_the_module_its_job_runs_after_it() -> None:
    walk = walks.checked(
        "w", {"seed": "rg-texts", "segments": SEGMENTS, "after": "tests.e2e.x"}, "w"
    )
    without = walks.checked("w", {"seed": "rg-texts", "segments": SEGMENTS}, "w")

    assert (walk.after, without.after) == ("tests.e2e.x", None)
    for wrong in ("", "tests/e2e/x.py", "tests.e2e.x --flag", 3):
        with pytest.raises(sandbox_runner.SandboxError, match="`after`"):
            walks.checked("w", {"seed": "rg-texts", "segments": SEGMENTS, "after": wrong}, "w")


def _app(request: httpx2.Request) -> httpx2.Response:
    """The app's answers: a bearer session for Ada's password, and a project list only to a
    request that carries that session."""
    if request.url.path == "/api/accounts/sessions":
        body = json.loads(request.content)
        if body == {"email": "ada@example.invalid", "password": PASSWORD, "transport": "bearer"}:
            return httpx2.Response(201, json={"session_token": TOKEN})
        return httpx2.Response(401)
    if request.headers.get("Authorization") == f"Bearer {TOKEN}":
        return httpx2.Response(200, json=[{"id": "p1", "name": "Fictional demo"}])
    return httpx2.Response(401)


def _after(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: object) -> tuple[int, Path]:
    seed = tmp_path / "seed"
    seed.mkdir(parents=True)
    accounts = {
        "administrator": {"email": "ada@example.invalid", "name": "Ada", "password": PASSWORD}
    }
    (seed / sandbox_seed.ACCOUNTS_FILE).write_bytes(readable_json_bytes(accounts))
    out = tmp_path / "after"
    monkeypatch.setattr("sys.argv", ["after", sandbox_seed.AFTER_FLAG])
    monkeypatch.setenv(sandbox_seed.SEED_OUT_VARIABLE, str(seed))
    monkeypatch.setenv(sandbox_seed.AFTER_OUT_VARIABLE, str(out))
    monkeypatch.setenv(sandbox_seed.ORIGIN_VARIABLE, "http://127.0.0.1:5999")
    code = sandbox_seed.after_walk(step, transport=httpx2.MockTransport(_app))  # type: ignore[arg-type]
    return code, out


# Spec: sandbox_seed.after_walk: its step reads the app signed in as the seed's person and
# writes into the walk's results; a file holding the session's token or the person's
# password is removed and the run fails; what the step prints reaches the log redacted
# (rule: no credential in any log or result file).
def test_an_after_step_reads_signed_in_and_keeps_no_credential(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def reads(session: ApiSession, out: Path) -> None:
        projects = session.client.get("/api/projects", headers=session.headers)
        (out / "projects.json").write_text(compact_json_text(projects.json()), encoding="utf-8")

    def leaks(session: ApiSession, out: Path) -> None:
        reads(session, out)
        print(session.headers)  # noqa: T201 - what a careless step does
        (out / "headers.txt").write_text(str(session.headers), encoding="utf-8")
        raise RuntimeError(PASSWORD)

    code, out = _after(tmp_path / "reads", monkeypatch, reads)
    leaked_code, leaked_out = _after(tmp_path / "leaks", monkeypatch, leaks)

    assert code == 0
    assert json.loads((out / "projects.json").read_bytes()) == [
        {"id": "p1", "name": "Fictional demo"}
    ]
    assert leaked_code == 1
    assert sorted(path.name for path in leaked_out.iterdir()) == ["projects.json"]
    printed = capsys.readouterr()
    assert "REDACTED" in printed.out
    assert TOKEN not in printed.out + printed.err
    assert PASSWORD not in printed.out + printed.err
