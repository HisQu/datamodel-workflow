"""The web app's workspace rules for the one-owner check (`scripts/check_one_owner.py`), which owns
traversal and baseline policy.

Six rules of the workspace check (`docs/components/web-app.md`, WA-13), over `frontend/src/`:

- `pane-layout`: only the workspace owner places a page beside another. An import of
  `ResizableSplitPane` elsewhere is a finding, except in a named local inspector.
- `beside-state`: the private `beside` link protocol. `beside` as a query key, a URL
  parameter, or a storage key or scope, an import from a `beside/` folder, or a file in one, is
  a finding. The word as another option's value (the workspace's `placement: "beside"`), a JSX
  prop or a message key is not.
- `split-address`: only the workspace owner writes `split`. `split` as a string or a query key
  elsewhere is a finding.
- `work-start-modal`: work starts in the Thread view, not in a modal. An import of `ModalShell`
  is a finding, except for the named short decisions and readers.
- `thread-start`: only the Thread view's preparation starts a Thread, a fork or a batch.
- `view-lookup`: views own their lookups (ADR-0039). Work tabs show several views in one
  document, so feature code finds its elements in its own element (a ref) and reads a selection
  through `shared/selection/`. `document.getElementById`, `document.querySelector(All)` or a
  `getSelection` call in `frontend/src/features/` is a finding.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final, NamedTuple

from one_owner_sources import code_lines

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

_WEB_SOURCES: Final = frozenset({".ts", ".tsx"})


class _WebRule(NamedTuple):
    name: str
    roots: tuple[str, ...]
    owners: tuple[str, ...]
    fix: str
    sites: Callable[[Path], Iterator[int]]


def _import_of(module: str) -> re.Pattern[str]:
    """An import, re-export or dynamic import whose module specifier ends in `module`."""
    return re.compile(rf"""(?:\bfrom|\bimport)\s*\(?\s*["'](?:[^"']*/)?{module}(?:\.tsx?)?["']""")


def _query_key(word: str) -> re.Pattern[str]:
    """`word` as a whole string, or as a key in a query string; not a JSX prop or a message key."""
    return re.compile(rf"""(["'`]){word}\1|[?&"'`]{word}=""")


def _key_use(word: str) -> re.Pattern[str]:
    """`word` as a query key, a URL parameter, or a storage key or scope (WA-13); nothing else."""
    quoted = rf"""(?:"{word}"|'{word}'|`{word}`)"""
    in_a_string = rf"""["'`][^"'`\s]*\b{word}\b[^"'`\s]*["'`]"""
    return re.compile(
        "|".join(
            (
                # A URL parameter: `?beside=source`, `&beside=`, a string starting with it.
                rf"""[?&"'`]{word}=""",
                # A key of a query: `query.get("beside")`, `params.set('beside', …)`.
                rf"""\.(?:get|getAll|has|set|append|delete)\(\s*{quoted}""",
                # A key in a query built from an object: `new URLSearchParams({ beside: … })`.
                rf"""\bURLSearchParams\(\s*\{{[^}}]*\b{word}\s*:""",
                # A constant that names the key or the scope: `BESIDE_QUERY_KEY = "beside"`.
                rf"""\b\w*(?i:key|param|scope|query)\w*\s*(?::[^=]+)?=\s*{quoted}""",
                # A storage key or scope: `storageScope="beside"`, `storageKey: "dmw.beside.width"`.
                rf"""\bstorage(?:Scope|Key)\s*[=:]\s*\{{?[^\n]*?{in_a_string}""",
                rf"""\b(?:local|session)Storage\.\w+\(\s*{in_a_string}""",
            )
        )
    )


_SPLIT_PANE_IMPORT: Final = _import_of("ResizableSplitPane")
_BESIDE_KEY: Final = _key_use("beside")
_BESIDE_FOLDER_IMPORT: Final = _import_of(r"""beside/[^"']+""")
_SPLIT_KEY: Final = _query_key("split")
_MODAL_IMPORT: Final = _import_of("ModalShell")
# A call, not the declaration in `api/`. A batch starts when it is planned and when started,
# with "start" or with a control chosen at run time.
_WORK_START_CALL: Final = re.compile(
    r"""(?<!function )\b(?:startThread|forkThread|planBatch)\("""
    r"""|\bcontrolBatch\([^)]*(?:["']start["']|,\s*[A-Za-z_$][\w$]*\s*\))"""
)
# A lookup across the whole document: by id or selector, or the document's selection.
_DOCUMENT_LOOKUP: Final = re.compile(
    r"""\bdocument\.(?:getElementById|querySelector(?:All)?)\s*\(|\bgetSelection\s*\("""
)


def _web_line_sites(*patterns: re.Pattern[str]) -> Callable[[Path], Iterator[int]]:
    """The code lines of a web source file that match any of `patterns`."""

    def sites(path: Path) -> Iterator[int]:
        if path.suffix in _WEB_SOURCES:
            for number, line in code_lines(path):
                if any(pattern.search(line) for pattern in patterns):
                    yield number

    return sites


def beside_state_sites(path: Path) -> Iterator[int]:
    lines = set(_web_line_sites(_BESIDE_KEY, _BESIDE_FOLDER_IMPORT)(path))
    if path.suffix in _WEB_SOURCES and "beside" in path.parent.parts:
        lines.add(1)  # the file itself belongs to the protocol
    yield from sorted(lines)


WEB_RULES: Final = (
    _WebRule(
        name="pane-layout",
        roots=("frontend/src",),
        owners=(
            "frontend/src/ui/layout/",
            # A local inspector: the term tree beside the term's detail, inside one page.
            "frontend/src/features/ontology/viewer/OntologyViewer.tsx",
        ),
        fix=(
            "open the route beside with workspace.open(route, { placement: \"beside\" }) (WA-10, F90); "
            "a local inspector needs an owner entry with its reason"
        ),
        sites=_web_line_sites(_SPLIT_PANE_IMPORT),
    ),
    _WebRule(
        name="beside-state",
        roots=("frontend/src",),
        owners=("frontend/src/shell/workspace/legacyLinks.ts",),
        fix="layout belongs to the workspace owner (WA-10); old links are translated in legacyLinks.ts",
        sites=beside_state_sites,
    ),
    _WebRule(
        name="split-address",
        roots=("frontend/src",),
        owners=("frontend/src/shell/workspace/",),
        fix="use usePaneQuery(); only the workspace owner writes split (WA-10)",
        sites=_web_line_sites(_SPLIT_KEY),
    ),
    _WebRule(
        name="work-start-modal",
        roots=("frontend/src",),
        owners=(
            "frontend/src/ui/overlays/",
            # The workspace owner's one question, "Open in split view?" (WA-10).
            "frontend/src/shell/workspace/",
            # Short decisions that start no work (WA-11): an unsaved draft, attaching a
            # connector, handing off, and New project with its name only (WA-5).
            "frontend/src/features/processAuthoring/draft/UnsavedDraftGuard.tsx",
            "frontend/src/features/threads/hosting/AttachConnectorDialog.tsx",
            "frontend/src/features/threads/hosting/HandOffDialog.tsx",
            "frontend/src/projects/create/NewProjectDialog.tsx",
            # Snoozing a Thread in your own list until a chosen time (F44).
            "frontend/src/features/threads/list/ThreadRowActions.tsx",
            "frontend/src/features/threads/hosting/RenameThreadDialog.tsx",  # Its title (F68).
            "frontend/src/features/access/group/NewGroupDialog.tsx",  # A group's name (GS-1).
            "frontend/src/features/access/group/RenameGroupDialog.tsx",  # Its new name.
            "frontend/src/features/access/group/CurateKindsDialog.tsx",  # Kinds it curates.
            "frontend/src/features/access/changes/ReasonDialog.tsx",  # Why its keys (GS-4).
            "frontend/src/features/access/invitations/InviteDialog.tsx",  # Addresses (GS-7).
            "frontend/src/features/access/joinLinks/NewJoinLinkDialog.tsx",  # Link terms.
            # An account into a project's group, which starts no work (F127).
            "frontend/src/features/administration/accounts/AddToProject.tsx",
            # Full-size readers of a text or a picture, which start no work (WA-11).
            "frontend/src/ui/content/source/SourceView.tsx",
            "frontend/src/ui/content/source/SourceDiff.tsx",
            "frontend/src/ui/content/ImageStrip.tsx",
        ),
        fix=(
            "work starts in the Thread view: threads.prepare(intent) (WA-11); "
            "a short decision needs an owner entry with its reason"
        ),
        sites=_web_line_sites(_MODAL_IMPORT),
    ),
    _WebRule(
        name="thread-start",
        roots=("frontend/src",),
        owners=("frontend/src/features/threads/prepare/",),
        fix="start work through threads.prepare(intent) (WA-11)",
        sites=_web_line_sites(_WORK_START_CALL),
    ),
    _WebRule(
        name="view-lookup",
        roots=("frontend/src/features",),
        # The selection's owner, `frontend/src/shared/selection/`, lies outside the features.
        owners=(),
        fix=(
            "find it in the view's own element (a ref, then element.querySelector), and read the "
            "selection with selectedRangeIn from shared/selection (WA-10, ADR-0039): another tab "
            "may show the same view"
        ),
        sites=_web_line_sites(_DOCUMENT_LOOKUP),
    ),
)
