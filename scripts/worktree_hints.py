"""What a refused `just wt` retire or purge tells a person to do (scripts/worktree_guards.py):
where a package's own notes belong, and why what looks like Lords Command's copies stays. Moved
out of worktree_guards.py as it was (wt-retire, 20 Dec), so the guards keep room under 500 lines."""

from __future__ import annotations

from typing import Final

# Where Lords Command renders into a checkout, named in a refusal only (lords_hint).
LORDS_PATHS: Final = (".lords/", ".claude/skills/")
LORDS_FILES: Final = frozenset({"CLAUDE.local.md", "AGENTS.override.md"})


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
