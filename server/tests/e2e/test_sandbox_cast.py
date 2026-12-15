"""The held stacks' password stays with the sandbox: only the cast names it and only the sandbox
tool and the staged worlds use the cast, so no server code, seed or deploy path makes an account
with it; and the shipped password rule accepts it as it is."""

import os
import tomllib
from pathlib import Path

from tests.e2e.sandbox_cast import HELD_PASSWORD, new_password

ROOT = Path(__file__).resolve().parents[3]
CAST = "server/tests/e2e/sandbox_cast.py"
SANDBOX = ("server/tests/e2e/", "scripts/sandbox_runner/")
DEFAULTS = ROOT / "server/src/dmw/kernel/configuration_defaults.toml"
SKIPPED = {".git", ".venv", "node_modules", "__pycache__", "dist", "build", ".local"}
TEXT = {".py", ".toml", ".json", ".yml", ".yaml", ".md", ".sh", ".ts", ".tsx", ".mjs", ".ps1"}


def _naming(text: str) -> set[str]:
    """The tree's text files that hold `text` (the gate's snapshot is no git checkout)."""
    found = set()
    for folder, folders, files in os.walk(ROOT):
        folders[:] = [name for name in folders if name not in SKIPPED]
        for name in files:
            path = Path(folder, name)
            if path.suffix in TEXT and text in path.read_text(encoding="utf-8", errors="ignore"):
                found.add(path.relative_to(ROOT).as_posix())
    return found


def test_only_the_sandbox_reaches_the_held_password() -> None:
    assert _naming(HELD_PASSWORD) == {CAST}
    assert all(user.startswith(SANDBOX) for user in _naming("sandbox_cast"))


def test_a_held_stack_has_one_password_that_the_shipped_rule_accepts() -> None:
    defaults = tomllib.loads(DEFAULTS.read_text(encoding="utf-8"))
    assert len(HELD_PASSWORD) >= defaults["accounts"]["password_minimum_length"]
    assert new_password(held=True) == HELD_PASSWORD
    assert new_password(held=False) != new_password(held=False)
