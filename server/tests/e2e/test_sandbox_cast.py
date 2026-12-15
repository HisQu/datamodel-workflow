"""The held stacks' password stays with the sandbox: only the cast names it and only the sandbox
tool and the staged worlds use the cast, so no server code, seed or deploy path makes an account
with it; and the shipped password rule accepts it as it is."""

import subprocess
import tomllib
from pathlib import Path

from tests.e2e.sandbox_cast import HELD_PASSWORD, new_password

ROOT = Path(__file__).resolve().parents[3]
CAST = "server/tests/e2e/sandbox_cast.py"
SANDBOX = ("server/tests/e2e/", "scripts/sandbox_runner/")
DEFAULTS = ROOT / "server/src/dmw/kernel/configuration_defaults.toml"


def _naming(text: str) -> set[str]:
    git = ["git", "grep", "-l", "-F", text]
    return set(subprocess.run(git, cwd=ROOT, capture_output=True, text=True).stdout.split())  # noqa: S603, PLW1510


def test_only_the_sandbox_reaches_the_held_password() -> None:
    assert _naming(HELD_PASSWORD) == {CAST}
    assert all(user.startswith(SANDBOX) for user in _naming("sandbox_cast"))


def test_a_held_stack_has_one_password_that_the_shipped_rule_accepts() -> None:
    defaults = tomllib.loads(DEFAULTS.read_text(encoding="utf-8"))
    assert len(HELD_PASSWORD) >= defaults["accounts"]["password_minimum_length"]
    assert new_password(held=True) == HELD_PASSWORD
    assert new_password(held=False) != new_password(held=False)
