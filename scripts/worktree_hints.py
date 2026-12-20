"""What a refused `just wt` retire or purge tells a person to do (scripts/worktree_guards.py):
where a package's own notes belong, why what looks like Lords Command's copies stays, and what to
do with a person's own settings. Moved out of worktree_guards.py (wt-retire, 20 Dec), so the
guards keep room under 500 lines."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path

# Where Lords Command renders into a checkout, named in a refusal only (lords_hint).
LORDS_PATHS: Final = (".lords/", ".claude/skills/")
LORDS_FILES: Final = frozenset({"CLAUDE.local.md", "AGENTS.override.md"})
# The stray a person most likely meets in a tree, which can hold their own settings: the tool
# never removes it, and its refusal says to move or delete it by hand (orchestrator, 20 Dec).
LOCAL_SETTINGS: Final = ".claude/settings.local.json"


def scratch_hint(package: str) -> str:
    """Where a package's own notes and logs belong, so they move with it (`just wt new` says so)."""
    return (
        f"\n(notes, scratch and logs belong in {package}.scratch or {package}.logs beside the tree)"
    )


def lords_hint(paths: list[str]) -> str:
    """Why what looks like Lords Command's copies among `paths` stays: only Lords knows which are
    its own (WT-L, two Sol rounds), and it takes back only those."""
    if not any(path.startswith(LORDS_PATHS) or path in LORDS_FILES for path in paths):
        return ""
    return (
        "\n(`lords uninstall --place`, which retire runs, takes back only Lords' own copies as it"
        " wrote them: a person decides on these)"
    )


def settings_hint(tree: Path, paths: list[str]) -> str:
    """What to do with a person's own local settings in `tree` when `paths` names them or the
    folder holding them."""
    named = any(path == LOCAL_SETTINGS or LOCAL_SETTINGS.startswith(f"{path}/") for path in paths)
    if not named or not (tree / LOCAL_SETTINGS).is_file():
        return ""
    return (
        f"\n({LOCAL_SETTINGS} can hold a person's own settings, so no retire or purge removes it:"
        " move it out of the tree or delete it by hand, then run the command again)"
    )
