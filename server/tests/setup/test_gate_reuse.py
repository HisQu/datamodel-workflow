"""A static check reuses an earlier pass only on the same inputs (REUSE-01): a changed, added
or removed input file, or a changed recipe, runs it again; a file outside its inputs does not.
Only a pass is recorded; `--fresh` and an unknown DMW_ setting read no record; checks outside
the reusable list always run. Fictional snapshots only; nothing is run."""

from __future__ import annotations

import contextlib
import importlib
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"
RECIPE: Final = '{"recipe": "npm --prefix frontend run check"}'


def module(name: str) -> ModuleType:
    sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module(f"gate_runner.{name}")


@pytest.fixture
def reuse(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    found = module("reuse")
    monkeypatch.setattr(found, "_environment_digest", lambda: "fictional tools")
    for name in [name for name in os.environ if name.upper().startswith("DMW_")]:
        monkeypatch.delenv(name)
    return found


def snapshot_with(root: Path, files: dict[str, str]) -> Path:
    """A snapshot slot holding `files` and their tracked-file list, as the gate writes them."""
    snapshot = root / "gate"
    for name, text in files.items():
        (snapshot / name).parent.mkdir(parents=True, exist_ok=True)
        (snapshot / name).write_text(text, encoding="utf-8")
    (snapshot / ".gate-tracked-files").write_bytes(b"\0".join(name.encode() for name in files))
    return snapshot


WEB: Final = {
    "frontend/src/main.ts": "export {};\n",
    "schema/live.schema.json": "{}\n",
    "server/src/app.py": "pass\n",
}


def key(reuse: ModuleType, root: Path, files: dict[str, str], recipe: str = RECIPE) -> str:
    cache = reuse.ReuseCache.open(snapshot_with(root, files), fresh=False)
    found: str = cache.key("check-web", recipe)
    return found


def test_the_key_follows_exactly_the_checks_inputs(reuse: ModuleType, tmp_path: Path) -> None:
    def key_in(name: str, files: dict[str, str], recipe: str = RECIPE) -> str:
        return key(reuse, tmp_path / name, files, recipe)

    base = key_in("base", WEB)

    assert key_in("same", dict(WEB)) == base
    assert key_in("outside", {**WEB, "server/src/app.py": "print()\n"}) == base
    assert key_in("edited", {**WEB, "frontend/src/main.ts": "export const a = 1;\n"}) != base
    assert key_in("added", {**WEB, "frontend/src/new.ts": "export {};\n"}) != base
    removed = {name: text for name, text in WEB.items() if name != "schema/live.schema.json"}
    assert key_in("removed", removed) != base
    renamed = {"frontend/src/start.ts" if n.endswith("main.ts") else n: t for n, t in WEB.items()}
    assert key_in("renamed", renamed) != base
    assert key_in("recipe", WEB, '{"recipe": "npm --prefix frontend run test"}') != base


def test_only_a_matching_sound_record_is_reused(reuse: ModuleType, tmp_path: Path) -> None:
    snapshot = snapshot_with(tmp_path, WEB)
    cache = reuse.ReuseCache.open(snapshot, fresh=False)
    web = cache.key("check-web", RECIPE)

    assert cache.key("check-generated", RECIPE) is None, "never reused"
    assert cache.earlier("check-web", web) is None
    cache.record("check-web", web, "dmw-gate-0000abcd", "0000abc", "2026-10-27T17:00:00+00:00")
    assert cache.earlier("check-web", web) == {
        "run_id": "dmw-gate-0000abcd",
        "commit": "0000abc",
        "key": web,
        "passed_at": "2026-10-27T17:00:00+00:00",
    }
    assert reuse.ReuseCache.open(snapshot, fresh=True).earlier("check-web", web) is None
    (tmp_path / "gate-reuse" / "check-web" / f"{web}.json").write_text("{", encoding="utf-8")
    assert cache.earlier("check-web", web) is None


def test_an_unknown_dmw_setting_reads_no_record(
    reuse: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    snapshot = snapshot_with(tmp_path, WEB)
    cache = reuse.ReuseCache.open(snapshot, fresh=False)
    web = cache.key("check-web", RECIPE)
    cache.record("check-web", web, "dmw-gate-0000abcd", "0000abc", "2026-10-27T17:00:00+00:00")
    monkeypatch.setenv("DMW_TEST_NUMERIC", "1")

    refusing = reuse.ReuseCache.open(snapshot, fresh=False)

    assert refusing.refused == "the environment sets DMW_TEST_NUMERIC"
    assert refusing.earlier("check-web", web) is None


@pytest.mark.usefixtures("reuse")
def test_a_second_gate_reuses_a_pass_and_still_runs_the_rest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    static, phases_module = module("static_checks"), module("phases")
    snapshot = snapshot_with(tmp_path, WEB)
    justfile = static.Justfile(
        recipes={
            "check-except-server-tests": {
                "body": [],
                "dependencies": [{"recipe": "check-web"}, {"recipe": "check-generated"}],
            },
            "check-web": {"body": [["npm --prefix frontend run check"]], "dependencies": []},
            "check-generated": {"body": [["python check_generated.py"]], "dependencies": []},
        },
        settings={},
        assignments={},
    )
    ran: list[str] = []
    failing: set[str] = {"check-web"}

    def just(argv: list[str], *_args: object, **_kwargs: object) -> str:
        ran.append(argv[-1])
        if argv[-1] in failing:
            message = f"`just {argv[-1]}` failed (exit 1)."
            raise static.GateError(message)
        return ""

    monkeypatch.setattr(static.Justfile, "read", classmethod(lambda _cls, _snapshot: justfile))
    monkeypatch.setattr(static, "run", just)
    monkeypatch.setattr(static, "tool", lambda name: name)

    def gate(run_id: str) -> list[tuple[str, str]]:
        phases = phases_module.PhaseLog(run_id, "0000abc", phases_module.Scope.FULL)
        with contextlib.suppress(static.GateError):
            static.run_static_checks(snapshot, phases, fresh=False)
        return [(phase.name, str(phase.status)) for phase in phases.phases]

    assert gate("dmw-gate-00000001") == [("check-web", "failed")]
    failing.clear()
    assert gate("dmw-gate-00000002") == [("check-web", "passed"), ("check-generated", "passed")]
    assert gate("dmw-gate-00000003") == [("check-web", "reused"), ("check-generated", "passed")]
    assert ran == ["check-web", "check-web", "check-generated", "check-generated"]
