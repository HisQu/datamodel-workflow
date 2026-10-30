# ruff: noqa: S603, S607
# The subprocesses run fixed git commands and this check against disposable fixture repositories.
"""Spec: Johannes's explicit-typing contract and ratchet-baselines forbid new escapes."""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/check_typing_escapes.py"


def write(root: Path, relative: str, text: str) -> None:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    write(tmp_path, "scripts/typing_escapes_baseline.toml", "entries = []\n")
    return tmp_path


def check(root: Path, *flags: str) -> subprocess.CompletedProcess[str]:
    if (root / ".git").exists():
        subprocess.run(["git", "-C", str(root), "add", "server", "frontend"], check=True)
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *flags],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("python", "typescript", "kind"),
    [
        (
            'text = "Any cast(x) # type: ignore"\n# Any cast(x)\n',
            'const text = "any x! @ts-ignore"; // any x!\nconst ok = x != y;\n',
            None,
        ),
        ("from typing import Any as Opaque\nx: Opaque\n", "", "any"),
        ("from typing import Any, TypeAlias\nAlias: TypeAlias = list[Any]\n", "", "any"),
        ("import typing\nAlias = typing.Any\n", "", "any"),
        ('from typing import Any, TypeVar\nT = TypeVar("T", bound=Any)\n', "", "any"),
        (
            "from typing import Any\nfrom typing_extensions import TypeAliasType\n"
            'Alias = TypeAliasType("Alias", value=list[Any])\n',
            "",
            "any",
        ),
        ("from typing import Any\ntype Alias[T: Any = Any] = list[T]\n", "", "any"),
        ("", "const View = () => <div>// @ts-ignore</div>;\n", None),
        ("", "const View = () => <div>{/* @ts-ignore */}</div>;\n", "ts-directive"),
        ("", "const x = value!;\n", "non-null"),
        ("", "const x = (value as unknown) as string;\n", "as-unknown-as"),
        ("", "let x: any;\n", "any-type"),
        ("x = 1 # pyright: ignore[reportUnknown]\n", "", "type-ignore"),
        ("from typing import cast as narrow\nx = narrow(int, value)\n", "", "cast"),
        ("", "// @ts-expect-error\nlet x = 1;\n", "ts-directive"),
        ("", "function f() { /* @ts-ignore */ }\n", "ts-directive"),
        ("", "/* eslint-disable */\nlet x = 1;\n", "eslint-type-disable"),
        (
            "",
            "// eslint-disable-next-line @typescript-eslint/no-unnecessary-condition\nlet x = 1;\n",
            "eslint-type-disable",
        ),
    ],
)
def test_only_requested_syntax_in_product_code_counts(
    repository: Path, python: str, typescript: str, kind: str | None
) -> None:
    """Spec: the task's syntax cases count occurrences; strings, ordinary comments and != do not."""
    write(repository, "server/src/example.py", python)
    write(repository, "frontend/src/example.tsx", typescript)
    result = check(repository)
    assert result.returncode == (0 if kind is None else 1), result.stderr
    if kind is None:
        assert "0 escape(s)" in result.stdout
    else:
        assert f"{kind}: new escape" in result.stderr


@pytest.mark.parametrize("remaining", [0, 1])
def test_a_lower_count_fails_until_tightened(repository: Path, remaining: int) -> None:
    """Spec: ratchet-baselines requires lowering/removing stale entries, preserving their reason."""
    write(repository, "server/src/example.py", "from typing import Any\n" + "x: Any\n" * remaining)
    write(repository, "frontend/src/example.ts", "")
    write(
        repository,
        "scripts/typing_escapes_baseline.toml",
        """[[entries]]
language = "python"
path = "server/src/example.py"
symbol = "<module>"
kind = "any"
count = 2
reason = "Fixture boundary awaits a typed input."
""",
    )
    before = check(repository)
    assert before.returncode == 1
    assert f"2 -> {remaining}; run with --tighten" in before.stderr
    assert check(repository, "--tighten").returncode == 0
    assert check(repository).returncode == 0
    baseline = (repository / "scripts/typing_escapes_baseline.toml").read_text()
    assert ("Fixture boundary" in baseline) == bool(remaining)


def test_tighten_does_not_accept_growth(repository: Path) -> None:
    """Spec: tightening never admits a new escape, including one in an existing symbol."""
    write(repository, "server/src/example.py", "from typing import Any\nx: Any\n")
    write(repository, "frontend/src/example.ts", "")
    assert check(repository, "--tighten").returncode == 1
    assert check(repository).returncode == 1


def test_gate_archives_read_only_the_existing_tracked_manifest(repository: Path) -> None:
    """Spec: gate_runner/cli.py supplies tracked paths for its Git-free archive snapshots."""
    root = repository / "snapshot"
    write(root, "scripts/typing_escapes_baseline.toml", "entries = []\n")
    write(root, "server/src/included.py", "from typing import Any\nx: Any\n")
    write(root, "server/src/unlisted.py", "from typing import Any\nx: Any\ny: Any\n")
    gate = importlib.import_module("gate_runner.common")
    write(root, gate.TRACKED_FILES, "server/src/included.py\0")
    result = check(root)
    assert result.returncode == 1
    assert "1 escape(s)" in result.stdout
    assert "included.py" in result.stderr
    assert "unlisted.py" not in result.stderr
