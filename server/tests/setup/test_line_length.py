"""`just check-line-length` bounds the web app's lines where Prettier can't wrap them (WEB-8): a
file may not gain a line longer than Prettier's print width, the one width
`frontend/.prettierrc.json` sets, and today's long lines are a baseline that only shrinks.
Fictional files only."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

guard = importlib.import_module("check_line_length")

WIDTH = 40


def _write(root: Path, relative: str, *lines: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")


def _tree(root: Path) -> Path:
    _write(root, "frontend/.prettierrc.json", f'{{ "printWidth": {WIDTH} }}')
    baseline = root / "baseline.toml"
    baseline.write_text("", encoding="utf-8")
    return baseline


def _listed(baseline: Path, path: str, count: int) -> None:
    baseline.write_text(
        f'[[files]]\npath = "{path}"\ncount = {count}\nreason = "fictional"\n', encoding="utf-8"
    )


def _run(root: Path, baseline: Path, *options: str) -> int:
    code: int = guard.main(["--root", str(root), "--baseline", str(baseline), *options])
    return code


def test_the_bound_is_the_formatters_print_width(tmp_path: Path) -> None:
    _tree(tmp_path)
    _write(tmp_path, "frontend/src/a.ts", "x" * WIDTH, "y" * (WIDTH + 1), "short")

    assert guard.bound(tmp_path) == WIDTH
    assert guard.long_lines(tmp_path, WIDTH) == {"frontend/src/a.ts": [2]}

    _write(tmp_path, "frontend/.prettierrc.json", "{}")
    with pytest.raises(ValueError, match="printWidth must be a positive integer"):
        guard.bound(tmp_path)


def test_a_new_long_line_fails_and_names_where_it_is(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    baseline = _tree(tmp_path)
    _write(tmp_path, "frontend/src/page/Page.tsx", "ok", "// " + "z" * WIDTH)

    assert _run(tmp_path, baseline) == 1
    error = capsys.readouterr().err
    assert "frontend/src/page/Page.tsx: 1 line(s) over 40 characters (line 2)" in error
    assert "npm --prefix frontend run format" in error


def test_a_listed_file_may_not_gain_a_long_line_and_the_list_only_shrinks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    baseline = _tree(tmp_path)
    long = "q" * (WIDTH + 5)
    _listed(baseline, "frontend/src/a.ts", 2)

    _write(tmp_path, "frontend/src/a.ts", long, long, long)
    assert _run(tmp_path, baseline) == 1
    assert "grew from 2 to 3 (lines 1, 2, 3)" in capsys.readouterr().err

    _write(tmp_path, "frontend/src/a.ts", long, "short")
    assert _run(tmp_path, baseline) == 1
    assert "fell from 2 to 1" in capsys.readouterr().err
    assert _run(tmp_path, baseline, "--tighten") == 0
    assert _run(tmp_path, baseline) == 0

    _write(tmp_path, "frontend/src/a.ts", "short")
    assert _run(tmp_path, baseline, "--tighten") == 0
    assert guard.Baseline(baseline, "files", ("path",), "count").entries == {}


def test_tightening_never_adds_a_file(tmp_path: Path) -> None:
    baseline = _tree(tmp_path)
    _write(tmp_path, "frontend/src/a.ts", "w" * (WIDTH + 1))

    assert _run(tmp_path, baseline, "--tighten") == 1
    assert baseline.read_text(encoding="utf-8") == ""


# Spec: the check bounds what Prettier formats (the web app's code, its scripts and configs);
# vendored code keeps its upstream's lines (its pin compares the folder byte for byte),
# generated code is the generator's, and Python's line length is ruff's.
def test_everything_the_formatter_formats_is_bounded(tmp_path: Path) -> None:
    _tree(tmp_path)
    long = "v" * (WIDTH + 1)
    _write(tmp_path, "frontend/src/vendor/view/Text.tsx", long)
    _write(tmp_path, "frontend/src/api/generated/openapiSchema.ts", long)
    _write(tmp_path, "frontend/node_modules/x/index.js", long)
    _write(tmp_path, "server/src/module.py", long)
    _write(tmp_path, "connector/src/main.ts", long)
    _write(tmp_path, "frontend/src/vendors/Kept.tsx", long)
    _write(tmp_path, "frontend/src/styles/app.css", long)
    _write(tmp_path, "frontend/scripts/check.mjs", long)
    _write(tmp_path, "frontend/vite.config.ts", long)

    assert sorted(guard.long_lines(tmp_path, WIDTH)) == [
        "frontend/scripts/check.mjs",
        "frontend/src/styles/app.css",
        "frontend/src/vendors/Kept.tsx",
        "frontend/vite.config.ts",
    ]


def test_a_prettier_ignore_comment_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    baseline = _tree(tmp_path)
    _write(tmp_path, "frontend/src/Table.tsx", "// prettier-ignore", "const grid = [1,0,  0,1];")

    assert _run(tmp_path, baseline) == 1
    assert "frontend/src/Table.tsx:1: prettier-ignore" in capsys.readouterr().err


# Spec: the orchestrator's conditions on the packed list (20 Dec 2026): only single existing files
# may wait unformatted, so no glob or folder escapes the formatter, and their lines stay bounded.
def test_the_packed_list_holds_single_existing_files_whose_lines_stay_bounded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    baseline = _tree(tmp_path)
    long = "p" * (WIDTH + 1)
    _write(tmp_path, "frontend/src/Packed.tsx", long, long)
    _listed(baseline, "frontend/src/Packed.tsx", 2)
    _write(
        tmp_path,
        "frontend/.prettierignore",
        "src/api/generated",
        "",
        "# packed: files left unformatted until each is split.",
        "src/Packed.tsx",
    )
    assert _run(tmp_path, baseline) == 0

    _write(tmp_path, "frontend/src/Packed.tsx", long, long, long)
    assert _run(tmp_path, baseline) == 1
    assert "frontend/src/Packed.tsx: lines over 40 characters grew from 2 to 3" in (
        capsys.readouterr().err
    )

    _write(tmp_path, "frontend/src/Packed.tsx", long, long)
    for entry in ("src/features", "src/vendor/**"):
        _write(
            tmp_path,
            "frontend/.prettierignore",
            "src/api/generated",
            entry,
            "",
            "# packed: files left unformatted until each is split.",
            "src/Packed.tsx",
        )
        assert _run(tmp_path, baseline) == 1
        assert f"{entry!r} is neither a folder the formatter leaves" in capsys.readouterr().err
    for entry in ("src/features/**", "src", "src/Gone.tsx"):
        _write(
            tmp_path,
            "frontend/.prettierignore",
            "# packed: files left unformatted until each is split.",
            "src/Packed.tsx",
            entry,
        )
        assert _run(tmp_path, baseline) == 1
        assert f"{entry!r} in its packed section is not one existing file" in (
            capsys.readouterr().err
        )
