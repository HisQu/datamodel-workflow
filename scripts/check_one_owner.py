"""One job, one owner: fail when a rule that has an owner is written again elsewhere.

Two rules of the one-owner audit's check C-6 (`.local/ux-review/one-owner-audit/report.md`):

- `child-environment`: only `connector/src/childProcess/` builds a child process's
  environment. Anywhere else, the connector's whole `process.env` (passed, spread or used as
  a default, not one variable read by name) is a finding. `config/` reads the environment.
- `sparql-guard`: only `dmw.data.sparql_guard` decides which SPARQL may run. A regular
  expression that names `SERVICE`, or a `"SERVICE"` keyword constant, elsewhere is a finding.

One rule of the DMW process ontology (`docs/decisions-frontend.md`, V5, V18), over the code of the
server, the web app, the connector, the tools and the scripts:

- `process-vocabulary`: `dmw-process.ttl` is the one source of the ontology's IRIs and
  alignments; code refers to it through its loader (`DMWP.term`, `processTerm`). A finding is
  the ontology's namespace written out, a term IRI built by pasting a name onto the
  namespace constant, or, in the process code (`dmw.content.process`), a class the file puts
  a DMW class under (`rdfs:subClassOf`) named again. Seeds and tests are data and fixtures,
  not code, and are not checked.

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

One rule of the kernel's references (C1-01), over the server's code (`server/src/dmw`):

- `version-reference`: only `dmw.kernel.refs` (the text forms) and `dmw.kernel.reference_texts`
  (the field types built on them) read a version reference, `<id>@<object id>`. A regular
  expression or a field's `pattern=` that names `@` with a 40- or 64-character hash, or a
  `split`, `rsplit`, `partition` or `rpartition` on `"@"`, elsewhere is a finding; one on an
  e-mail address is not. Building a reference by pasting text is not checked here.

Today's sites are listed in `scripts/one_owner_baseline.toml`, each with a reason; a listed
file may not gain sites, and the list only shrinks. Test files are not checked. Run from the
repository root (`just check-one-owner`); `--root` checks another folder, which the check's own
test uses. Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

BASELINE_FILE: Final = Path(__file__).with_name("one_owner_baseline.toml")
SKIPPED_DIRECTORIES: Final = frozenset(
    {".git", ".local", ".venv", "node_modules", "__pycache__", "dist", "generated", "tests", "test"}
)
_TEST_FILE: Final = re.compile(r"\.test\.[cm]?[jt]sx?$")
_WEB_SOURCES: Final = frozenset({".ts", ".tsx"})

_WHOLE_ENVIRONMENT: Final = re.compile(r"\bprocess\.env\b(?!\s*(?:\[|\??\.))")
# The word, also right after a regex escape such as `\b` or `\s`.
_SERVICE_WORD: Final = re.compile(r"(?:(?<![A-Za-z])|(?<=\\[A-Za-z]))service(?![A-Za-z])", re.IGNORECASE)
_REGEX_LITERAL: Final = re.compile(r"(?<![\w)\]\"'`])/((?:[^/\\\n\[]|\\.|\[(?:[^\]\\\n]|\\.)*\])+)/[dgimsuy]*")
_REGEX_CONSTRUCTOR: Final = re.compile(r"\bRegExp\(\s*([\"'`])((?:[^\\]|\\.)*?)\1")
_PYTHON_REGEX_CALLS: Final = frozenset(
    {"compile", "match", "fullmatch", "search", "sub", "subn", "findall", "finditer", "split"}
)
# A version reference's object ID: a Git hash of 40 (SHA-1) or 64 (SHA-256) hex characters.
_OBJECT_ID_LENGTH: Final = re.compile(r"\{(?:40|64)\}")
_AT_SPLITS: Final = frozenset({"split", "rsplit", "partition", "rpartition"})

_VOCABULARY_FILE: Final = "server/src/dmw/content/process/graph/dmw-process.ttl"
_STANDARD_NAMESPACES: Final = "server/src/dmw/kernel/rdf_vocabularies.py"
_PROCESS_CODE: Final = "server/src/dmw/content/process/"
_CODE_SOURCES: Final = frozenset({".py", ".ts", ".tsx", ".mjs"})
_PREFIX: Final = re.compile(r"@prefix\s+([\w-]*):\s*<([^>]+)>\s*\.")
_SUBCLASS_OF: Final = re.compile(r"rdfs:subClassOf\s+((?:[\w-]+:\w+\s*,\s*)*[\w-]+:\w+)")
_NAMESPACE_INDEX: Final = re.compile(
    r"^(\w+):\s*Final\s*=\s*Namespace\(\"([^\"]+)\"\)", re.MULTILINE
)
_INDEXED_TERM: Final = re.compile(r"""\b(\w+)\[\s*["'](\w+)["']\s*\]""")
# The namespace constant, and a name a file binds it to, such as `_P = PROCESS_NAMESPACE` or
# `const { namespace } = processVocabulary`: pasting a term name onto any of them builds an IRI
# past the loader's check.
_NAMESPACE_CONSTANTS: Final = ("PROCESS_NAMESPACE", "processVocabulary.namespace")
_NAMESPACE_ALIAS: Final = re.compile(
    r"\b(\w+)\s*(?::[^=\n]+)?=\s*(?:PROCESS_NAMESPACE|processVocabulary\.namespace)\s*(?:;|$)",
    re.MULTILINE,
)
_DESTRUCTURED_NAMESPACE: Final = re.compile(
    r"\{[^}]*\bnamespace\b[^}]*\}\s*=\s*processVocabulary\b"
)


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


@dataclass(frozen=True, slots=True)
class Rule:
    name: str
    roots: tuple[str, ...]
    owners: tuple[str, ...]
    fix: str
    sites: Callable[[Path], Iterator[int]]


def _code_lines(path: Path) -> Iterator[tuple[int, str]]:
    """TypeScript lines that are not comment lines."""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.lstrip().startswith(("*", "/*", "//")):
            yield number, line


def whole_environment_sites(path: Path) -> Iterator[int]:
    if path.suffix == ".ts":
        yield from (number for number, line in _code_lines(path) if _WHOLE_ENVIRONMENT.search(line))


def service_pattern_sites(path: Path) -> Iterator[int]:
    if path.suffix == ".py":
        yield from _python_service_sites(path)
    elif path.suffix in {".ts", ".tsx", ".mjs"}:
        for number, line in _code_lines(path):
            bodies = [match[1] for match in _REGEX_LITERAL.finditer(line)]
            bodies += [match[2] for match in _REGEX_CONSTRUCTOR.finditer(line)]
            if any(_SERVICE_WORD.search(body) for body in bodies):
                yield number


def _web_line_sites(*patterns: re.Pattern[str]) -> Callable[[Path], Iterator[int]]:
    """The code lines of a web source file that match any of `patterns`."""

    def sites(path: Path) -> Iterator[int]:
        if path.suffix in _WEB_SOURCES:
            for number, line in _code_lines(path):
                if any(pattern.search(line) for pattern in patterns):
                    yield number

    return sites


def beside_state_sites(path: Path) -> Iterator[int]:
    lines = set(_web_line_sites(_BESIDE_KEY, _BESIDE_FOLDER_IMPORT)(path))
    if path.suffix in _WEB_SOURCES and "beside" in path.parent.parts:
        lines.add(1)  # the file itself belongs to the protocol
    yield from sorted(lines)


def _python_service_sites(path: Path) -> Iterator[int]:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value == "SERVICE":  # a keyword list; lower case is ordinary text
                yield node.lineno
        elif isinstance(node, ast.Call):
            function = node.func
            name = function.attr if isinstance(function, ast.Attribute) else ""
            patterns = [node.args[0]] if name in _PYTHON_REGEX_CALLS and node.args else []
            patterns += [keyword.value for keyword in node.keywords if keyword.arg == "pattern"]
            if any(
                isinstance(pattern, ast.Constant)
                and isinstance(pattern.value, str)
                and _SERVICE_WORD.search(pattern.value)
                for pattern in patterns
            ):
                yield node.lineno


def _literal_text(node: ast.expr) -> str:
    """A string's literal text; an f-string's literal parts, joined."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(
            part.value
            for part in node.values
            if isinstance(part, ast.Constant) and isinstance(part.value, str)
        )
    return ""


def _names_version_reference(pattern: str) -> bool:
    return "@" in pattern and _OBJECT_ID_LENGTH.search(pattern) is not None


def version_reference_sites(path: Path) -> Iterator[int]:
    if path.suffix != ".py":
        return
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if not isinstance(node, ast.Call):
            continue
        method = node.func.attr if isinstance(node.func, ast.Attribute) else ""
        first = _literal_text(node.args[0]) if node.args else ""
        # A regular expression, or a field's `pattern=` (Pydantic's Field, StringConstraints).
        patterns = [first] if method in _PYTHON_REGEX_CALLS else []
        patterns += [
            _literal_text(keyword.value) for keyword in node.keywords if keyword.arg == "pattern"
        ]
        if any(_names_version_reference(pattern) for pattern in patterns) or (
            # A split at "@"; an e-mail address splits there too, into local part and domain.
            method in _AT_SPLITS
            and first == "@"
            and isinstance(node.func, ast.Attribute)
            and "email" not in ast.unparse(node.func.value).lower()
        ):
            yield node.lineno


def _repository_of(path: Path) -> Path | None:
    for folder in path.parents:
        if (folder / _VOCABULARY_FILE).is_file():
            return folder
    return None


@cache
def _vocabulary_facts(repository: Path) -> tuple[str, frozenset[str], dict[str, str]]:
    """The ontology's namespace, the IRIs of the standard classes it aligns DMW classes
    under, and the server's standard namespace indexes by name, read from the files."""
    text = (repository / _VOCABULARY_FILE).read_text(encoding="utf-8")
    prefixes = dict(_PREFIX.findall(text))
    aligned = {
        prefixes[prefix] + name
        for objects in _SUBCLASS_OF.findall(text)
        for prefix, name in (term.strip().split(":", 1) for term in objects.split(","))
        if prefix != "dmwp" and prefix in prefixes
    }
    indexes_file = repository / _STANDARD_NAMESPACES
    indexes = (
        dict(_NAMESPACE_INDEX.findall(indexes_file.read_text(encoding="utf-8")))
        if indexes_file.is_file()
        else {}
    )
    return prefixes["dmwp"], frozenset(aligned), indexes


def _pasted_term(text: str) -> re.Pattern[str]:
    """A name pasted onto the namespace or one of this file's names for it."""
    names = {*_NAMESPACE_CONSTANTS, *_NAMESPACE_ALIAS.findall(text)}
    if _DESTRUCTURED_NAMESPACE.search(text):
        names.add("namespace")
    alternatives = "|".join(re.escape(name) for name in sorted(names))
    return re.compile(
        rf"\{{(?:{alternatives})\}}"
        rf"|(?<![\w.])(?:{alternatives})\s*\+"
        rf"|\+\s*(?:{alternatives})(?![\w.])"
    )


def process_vocabulary_sites(path: Path) -> Iterator[int]:
    repository = _repository_of(path)
    if path.suffix not in _CODE_SOURCES or repository is None:
        return
    namespace, aligned, indexes = _vocabulary_facts(repository)
    in_process_code = path.relative_to(repository).as_posix().startswith(_PROCESS_CODE)
    text = path.read_text(encoding="utf-8")
    pasted = _pasted_term(text)
    for number, line in enumerate(text.splitlines(), 1):
        named = {
            indexes[index] + name for index, name in _INDEXED_TERM.findall(line) if index in indexes
        }
        if (
            namespace.removesuffix("#") in line
            or pasted.search(line)
            or (in_process_code and (named & aligned or any(iri in line for iri in aligned)))
        ):
            yield number


RULES: Final = (
    Rule(
        name="process-vocabulary",
        roots=("server/src", "frontend/src", "connector/src", "tools", "scripts"),
        owners=(
            "server/src/dmw/content/process/graph/vocabulary.py",
            "frontend/src/api/content/processTerms.ts",
            # This check names the patterns it looks for.
            "scripts/check_one_owner.py",
            # The upgrade's old-to-new map names release 2's terms, which the ontology no
            # longer declares; it is deleted with the upgrade (V15, V21).
            "server/src/dmw/content/upgrades/process_ontology_1/term_map.py",
        ),
        fix=(
            "name the term through DMWP.term (server) or processTerm (web app); an alignment "
            "is an rdfs:subClassOf in dmw-process.ttl, and readers derive it with OWL 2 RL (VR-7)"
        ),
        sites=process_vocabulary_sites,
    ),
    Rule(
        name="child-environment",
        roots=("connector/src",),
        owners=("connector/src/childProcess/", "connector/src/config/"),
        fix="build it with childEnvironment(policy) from connector/src/childProcess/environment.ts",
        sites=whole_environment_sites,
    ),
    Rule(
        name="sparql-guard",
        roots=("server/src", "connector/src", "frontend/src", "tools", "scripts"),
        # This check names the pattern it looks for.
        owners=("server/src/dmw/data/sparql_guard.py", "scripts/check_one_owner.py"),
        fix="call federation_problem or update_is_refused from dmw.data.sparql_guard",
        sites=service_pattern_sites,
    ),
    Rule(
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
    Rule(
        name="beside-state",
        roots=("frontend/src",),
        owners=("frontend/src/shell/workspace/legacyLinks.ts",),
        fix="layout belongs to the workspace owner (WA-10); old links are translated in legacyLinks.ts",
        sites=beside_state_sites,
    ),
    Rule(
        name="split-address",
        roots=("frontend/src",),
        owners=("frontend/src/shell/workspace/",),
        fix="use usePaneQuery(); only the workspace owner writes split (WA-10)",
        sites=_web_line_sites(_SPLIT_KEY),
    ),
    Rule(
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
            # Renaming a Thread: its new title only (F68).
            "frontend/src/features/threads/hosting/RenameThreadDialog.tsx",
            # Full-size readers of a text, which start no work (WA-11).
            "frontend/src/ui/content/source/SourceView.tsx",
            "frontend/src/ui/content/source/SourceDiff.tsx",
        ),
        fix=(
            "work starts in the Thread view: threads.prepare(intent) (WA-11); "
            "a short decision needs an owner entry with its reason"
        ),
        sites=_web_line_sites(_MODAL_IMPORT),
    ),
    Rule(
        name="thread-start",
        roots=("frontend/src",),
        owners=("frontend/src/features/threads/prepare/",),
        fix="start work through threads.prepare(intent) (WA-11)",
        sites=_web_line_sites(_WORK_START_CALL),
    ),
    Rule(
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
    Rule(
        name="version-reference",
        roots=("server/src/dmw",),
        owners=("server/src/dmw/kernel/refs.py", "server/src/dmw/kernel/reference_texts.py"),
        fix=(
            "parse it once with dmw.kernel.refs (VersionRef.parse, CollectionVersionRef.parse, "
            "GitObjectId.parse), or type the field with dmw.kernel.reference_texts, and use its "
            "parts (C1-01): a local split or pattern guesses the shape again"
        ),
        sites=version_reference_sites,
    ),
)


def find(repository: Path) -> dict[tuple[str, str], list[int]]:
    """Every site of every rule outside its owners, keyed by rule name and POSIX path."""
    found: dict[tuple[str, str], list[int]] = {}
    for rule in RULES:
        for root in rule.roots:
            for path in _files(repository / root):
                relative = path.relative_to(repository).as_posix()
                if not relative.startswith(rule.owners) and (lines := list(rule.sites(path))):
                    found[rule.name, relative] = lines
    return found


def _files(root: Path) -> Iterator[Path]:
    """The files under `root`, never descending into a skipped folder."""
    for directory, folders, files in os.walk(root):
        folders[:] = [folder for folder in folders if folder not in SKIPPED_DIRECTORIES]
        yield from (Path(directory, file) for file in files if not _TEST_FILE.search(file))


def read_baseline(path: Path) -> Counter[tuple[str, str]]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    baseline: Counter[tuple[str, str]] = Counter()
    for entry in data.get("sites", []):
        if not entry.get("reason", "").strip():
            message = f"{path.name}: {entry['rule']} {entry['path']} has no reason."
            raise ValueError(message)
        baseline[entry["rule"], entry["path"]] = entry["count"]
    return baseline


def problems(found: dict[tuple[str, str], list[int]], baseline: Counter[tuple[str, str]]) -> list[str]:
    fixes = {rule.name: rule.fix for rule in RULES}
    result: list[str] = []
    for (rule, path), lines in sorted(found.items()):
        listed = baseline.get((rule, path), 0)
        if len(lines) > listed:
            where = ", ".join(f"{path}:{line}" for line in lines)
            result.append(f"[{rule}] {where}: {fixes[rule]} (baseline allows {listed}).")
        elif len(lines) < listed:
            result.append(
                f"[{rule}] {path}: {len(lines)} site(s), the baseline lists {listed}. "
                "Lower it in scripts/one_owner_baseline.toml."
            )
    result.extend(
        f"[{rule}] {path}: listed in the baseline but clean. Remove it from "
        "scripts/one_owner_baseline.toml."
        for (rule, path) in sorted(baseline)
        if (rule, path) not in found
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    parser.add_argument("--baseline", type=Path, default=BASELINE_FILE, help="baseline file")
    arguments = parser.parse_args(argv)
    found = find(arguments.root)
    reported = problems(found, read_baseline(arguments.baseline))
    for problem in reported:
        print(problem, file=sys.stderr)
    if not reported:
        print(f"One owner: {', '.join(rule.name for rule in RULES)} clean beyond the baseline.")
    return 1 if reported else 0


if __name__ == "__main__":
    sys.exit(main())
