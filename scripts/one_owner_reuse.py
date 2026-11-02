"""The workflow design's reuse rules for the one-owner check (`scripts/check_one_owner.py`): a job
that was built and vetted once is not written again beside its owner (`docs/workflow-design-
proposal.md` §0, "Mechanical guard"; Johannes, 2 Nov: "make sure that we don'T get new code for
thigns that already existed and were already vetted"). A site is a witness of the job in code,
never in a comment or a docstring:

- `abbreviation-expansion`: only the library's expand tool writes abbreviations out. A site names
  the table's format (`dmw-abbreviation-table/`) or v1's table keys (`Abkuerzung`,
  `Ausformulierung`), calls the Embedding package's own expansion
  (`resolve_text_with_abbreviations`, `--expand-abbreviations`), or defines a function named for
  expanding abbreviations.
- `slice-selection`: only `content/ontology/slice/` chooses an ontology slice. A site imports
  haiu, whose lexical selectors the slice adapts (CO-13), or defines a function named for choosing
  a slice that does not hand the choice to the slice (`select_ontology_slice`, `select_slice`).
- `example-ranking`: only the embedding package's adapter ranks examples: the library's
  `rank_examples`, over the index `embed_units` builds with the pinned HisQu/Embedding package
  (CO-3). A site imports an encoder, a vector index or vector maths (the `embedding` package
  itself among them), or defines a function named for ranking examples.
- `check-order`: only the check engine (`dmw.data.checks`, with its contract `dmw.kernel.checks`)
  decides which check runs when (F72). A site names a function the engine defines to run one
  kind of check, called or handed on (read from the engine's own source, so a runner it adds is
  covered), imports a reasoner or a SHACL library, or writes check kinds or phases in order, as a
  tuple or a list that is neither a set's content nor what `in` tests against.

A witness is syntax: a job written under a neutral name, without these formats and libraries, is
not caught, and the design's reuse ledger stays the review's list. Each Python source is parsed
once for all four rules. Standard library only.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

from one_owner_sources import code_without_comments

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

_ROOTS: Final = ("server/src", "server/seed", "frontend/src", "connector/src", "tools", "scripts")
_THIS_FILE: Final = "scripts/one_owner_reuse.py"  # It names the patterns it looks for.
_SCRIPTS: Final = frozenset({".mjs", ".js", ".ts", ".tsx"})
_ENGINE: Final = "server/src/dmw/data/checks"
_RUNNER: Final = re.compile(r"run_\w+_check")
_WORDS: Final = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
_SCRIPT_FUNCTION: Final = re.compile(
    r"\bfunction\s*\*?\s*([A-Za-z_$][\w$]*)"
    r"|\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\s+)?"
    r"(?:function\b|\([^)]*\)\s*(?::[^=]+)?=>|[A-Za-z_$][\w$]*\s*=>)"
)


@cache
def _script_import(modules: frozenset[str]) -> re.Pattern[str] | None:
    """An import, re-export, dynamic import or require of one of `modules`, or a path below it."""
    if not modules:
        return None
    names = "|".join(re.escape(module) for module in sorted(modules))
    return re.compile(
        rf"""(?:\bfrom|\bimport|\brequire)\s*\(?\s*["'](?:{names})(?:/[^"']*)?["']"""
    )


@dataclass(frozen=True, slots=True)
class _Function:
    line: int
    end_line: int
    name: str

    @property
    def words(self) -> frozenset[str]:
        return frozenset(word.lower() for word in _WORDS.findall(self.name))


@dataclass(frozen=True, slots=True)
class _Python:
    strings: tuple[tuple[int, str], ...]
    """Each string that is not a docstring."""
    names: tuple[tuple[int, str], ...]
    """Each name the code uses, defines or imports, and each imported module."""
    imports: tuple[tuple[int, str], ...]
    """Each imported module's first part."""
    functions: tuple[_Function, ...]
    calls: tuple[tuple[int, str], ...]
    """Each call's name, as `name(…)` or `….name(…)`."""
    sequences: tuple[tuple[int, str], ...]
    """A tuple or list of two or more members of one enumeration, by its name."""

    def calls_in(self, function: _Function) -> frozenset[str]:
        lines = range(function.line, function.end_line + 1)
        return frozenset(name for line, name in self.calls if line in lines)


def _sequence_of(node: ast.Tuple | ast.List) -> str | None:
    """The enumeration whose members `node` lists in order, if it lists two or more of one."""
    owners = {
        element.value.id
        for element in node.elts
        if isinstance(element, ast.Attribute) and isinstance(element.value, ast.Name)
    }
    members = sum(isinstance(element, ast.Attribute) for element in node.elts)
    return owners.pop() if len(owners) == 1 and members > 1 else None


@cache
def _parsed(source: bytes) -> _Python | None:
    """The facts of one Python source, kept by its content: four rules read each file. Bytes,
    so Python applies its own source encoding rules (a BOM, a coding declaration)."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None  # The server's lint owns malformed Python.
    docstrings: set[int] = set()
    unordered: set[int] = set()
    strings: list[tuple[int, str]] = []
    names: list[tuple[int, str]] = []
    imports: list[tuple[int, str]] = []
    functions: list[_Function] = []
    calls: list[tuple[int, str]] = []
    sequences: list[tuple[int, str]] = []
    # Breadth first: a statement comes before its own string, a test or a call before its tuple.
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str) and id(node) not in docstrings:
                strings.append((line, node.value))
        elif isinstance(node, ast.Name):
            names.append((line, node.id))
        elif isinstance(node, ast.Attribute):
            names.append((line, node.attr))
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            docstrings.add(id(node.value))  # A string alone as a statement documents.
        elif isinstance(node, ast.Compare):
            if any(isinstance(operator, ast.In | ast.NotIn) for operator in node.ops):
                unordered.update(id(operand) for operand in node.comparators)  # `kind in (…)`
        elif isinstance(node, ast.Call):
            called = node.func.id if isinstance(node.func, ast.Name) else None
            called = node.func.attr if isinstance(node.func, ast.Attribute) else called
            if called is not None:
                calls.append((line, called))
                if called in {"set", "frozenset"}:
                    unordered.update(id(argument) for argument in node.args)
        elif isinstance(node, ast.Tuple | ast.List):
            if id(node) not in unordered and (enumeration := _sequence_of(node)):
                sequences.append((line, enumeration))
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            functions.append(_Function(line, node.end_lineno or line, node.name))
            names.append((line, node.name))
        elif isinstance(node, ast.Import):
            imports += [(line, alias.name.split(".")[0]) for alias in node.names]
            names += [(line, alias.name) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            if node.level == 0:
                imports.append((line, node.module.split(".")[0]))
            names += [(line, node.module), *((line, alias.name) for alias in node.names)]
    return _Python(
        tuple(strings), tuple(names), tuple(imports), tuple(functions), tuple(calls),
        tuple(sequences),
    )


def _script_functions(lines: list[tuple[int, str]]) -> Iterator[_Function]:
    for number, line in lines:
        for match in _SCRIPT_FUNCTION.finditer(line):
            yield _Function(number, number, match[1] or match[2])


def _no_calls(_: _Function) -> frozenset[str]:
    return frozenset()  # Script functions name their job; delegation is read in Python only.


def _engine_runners(path: Path) -> frozenset[str]:
    """The functions the check engine defines to run one kind of check, read from its source in
    the repository that holds `path`."""
    root = next((folder for folder in path.parents if (folder / _ENGINE).is_dir()), None)
    engine = (root / _ENGINE).rglob("*.py") if root is not None else ()
    return frozenset(
        function.name
        for source in engine
        if (python := _parsed(source.read_bytes())) is not None
        for function in python.functions
        if _RUNNER.fullmatch(function.name)
    )


@dataclass(frozen=True, slots=True)
class _Witnesses:
    """What shows that a file does the job. A function counts when its name holds a word of each
    set in `named`, unless it calls one of `delegates`, the owner's own entry points."""

    fragments: frozenset[str] = frozenset()
    """Text that a string or a name holding it shows the job."""
    modules: frozenset[str] = frozenset()
    """Python modules, by their first part."""
    script_modules: frozenset[str] = frozenset()
    named: tuple[frozenset[str], frozenset[str]] | None = None
    delegates: frozenset[str] = frozenset()
    engine_runners: bool = False
    sequences: re.Pattern[str] | None = None

    def _mentioned(self, source: str) -> bool:
        """Whether the source writes a word some witness needs; only then is it read further.
        Built from the same fields, so it passes over no site they find, unless the source
        writes that word in pieces (`"dmw-abbreviation-" "table/1"`)."""
        lowered = source.lower()
        return (
            any(word in source for word in (*self.fragments, *self.modules, *self.script_modules))
            or (self.named is not None and any(word in lowered for word in self.named[0]))
            or (self.sequences is not None and self.sequences.search(source) is not None)
            or (self.engine_runners and _RUNNER.search(source) is not None)
        )

    def _named(self, function: _Function, calls: Callable[[_Function], frozenset[str]]) -> bool:
        return (
            self.named is not None
            and all(function.words & words for words in self.named)
            and not (self.delegates and calls(function) & self.delegates)
        )

    def sites(self, path: Path) -> Iterator[int]:
        if path.suffix != ".py" and path.suffix not in _SCRIPTS:
            return
        source = path.read_bytes()
        text = source.decode("utf-8", errors="replace")
        if not self._mentioned(text):
            return
        lines: set[int] = set()
        if path.suffix != ".py":
            code = code_without_comments(text)
            imports = _script_import(self.script_modules)
            lines |= {
                number
                for number, line in code
                if any(word in line for word in self.fragments)
                or (imports is not None and imports.search(line))
            }
            lines |= {f.line for f in _script_functions(code) if self._named(f, _no_calls)}
        elif (python := _parsed(source)) is not None:
            said = (*python.strings, *python.names)
            lines |= {line for line, words in said if any(word in words for word in self.fragments)}
            lines |= {line for line, module in python.imports if module in self.modules}
            lines |= {f.line for f in python.functions if self._named(f, python.calls_in)}
            # A runner named anywhere, called or handed on (`partial(run_shapes_check, …)`).
            runners = [(line, name) for line, name in python.names if _RUNNER.fullmatch(name)]
            if self.engine_runners and runners:
                engine = _engine_runners(path)
                lines |= {line for line, name in runners if name in engine}
            if self.sequences is not None:
                found = python.sequences
                lines |= {line for line, name in found if self.sequences.fullmatch(name)}
        yield from sorted(lines)


_ABBREVIATION: Final = frozenset({"abbreviation", "abbreviations", "abbrev", "abbr"})
_EXPANDING: Final = frozenset(
    {"expand", "expands", "expanded", "expanding", "expansion", "resolve", "resolves"}
    | {"resolved", "resolving", "replace", "unabbreviate"}
)
_SLICE: Final = frozenset({"slice", "slices"})
_CHOOSING: Final = frozenset(
    {"select", "selects", "selecting", "selection", "selector", "choose", "chooses", "pick"}
    | {"picks", "cut", "extract"}
)
_EXAMPLE: Final = frozenset({"example", "examples", "shot", "shots", "fewshot"})
_RANKING: Final = frozenset(
    {"rank", "ranks", "rerank", "ranking", "score", "scores", "scoring", "sort", "order"}
    | {"similar", "similarity", "nearest", "neighbours", "neighbors", "retrieve", "top"}
)

ABBREVIATION_EXPANSION: Final = _Witnesses(
    fragments=frozenset(
        {"dmw-abbreviation-table/", "Abkuerzung", "Ausformulierung", "--expand-abbreviations"}
        | {"resolve_abbreviations", "resolve_text_with_abbreviations"}
    ),
    named=(_ABBREVIATION, _EXPANDING),
)
SLICE_SELECTION: Final = _Witnesses(
    modules=frozenset({"haiu"}),
    named=(_SLICE, _CHOOSING),
    delegates=frozenset({"select_ontology_slice", "select_slice"}),
)
EXAMPLE_RANKING: Final = _Witnesses(
    modules=frozenset(
        {"embedding", "sentence_transformers", "transformers", "faiss", "hnswlib", "annoy"}
        | {"usearch", "numpy", "sklearn"}
    ),
    script_modules=frozenset(
        {"@xenova/transformers", "@huggingface/transformers", "faiss-node", "hnswlib-node"}
        | {"usearch", "vectra"}
    ),
    named=(_EXAMPLE, _RANKING),
)
CHECK_ORDER: Final = _Witnesses(
    modules=frozenset({"reasonable", "pyshacl", "owlrl"}),
    script_modules=frozenset({"rdf-validate-shacl", "shacl-engine", "eyereasoner", "eyeling"}),
    engine_runners=True,
    sequences=re.compile(r"\bCheck\w*(?:Kind|Phase|Stage|Step)\b"),
)

# These tuples become the check's existing Rule type; there is no parallel runner.
REUSE_RULES: Final = (
    (
        "abbreviation-expansion",
        _ROOTS,
        ("server/seed/library/items/tools/expand-abbreviations.mjs", _THIS_FILE),
        "write abbreviations out with the library's expand tool (expand_abbreviations, "
        "server/seed/library/items/tools/expand-abbreviations.mjs) and the bound abbreviation "
        "table, as a step of its own; what needs the expanded text reads that step's output",
        ABBREVIATION_EXPANSION.sites,
    ),
    (
        "slice-selection",
        _ROOTS,
        ("server/src/dmw/content/ontology/slice/", _THIS_FILE),
        "choose the slice with select_ontology_slice (content/ontology/slice/), through "
        "OntologyService.select_slice or builtin:select_ontology_slice@1; a new input or rule "
        "goes into the slice itself (D-19)",
        SLICE_SELECTION.sites,
    ),
    (
        "example-ranking",
        _ROOTS,
        (
            "server/seed/library/items/tools/embed-units.py",
            "server/seed/library/items/tools/rank-examples.py",
            # Exception approved by the orchestrator, 2 Nov 21:06, pending Johannes's review;
            # follow-up: one encoder.
            "server/seed/library/items/tools/encode-corpus.py",
            _THIS_FILE,
        ),
        "rank examples with the library's rank_examples (server/seed/library/items/tools/"
        "rank-examples.py) over embed_units' index, the adapter to the pinned HisQu/Embedding "
        "package (CO-3); a change goes into that adapter, or into the package as a pull request",
        EXAMPLE_RANKING.sites,
    ),
    (
        "check-order",
        _ROOTS,
        (f"{_ENGINE}/", "server/src/dmw/kernel/checks.py", _THIS_FILE),
        "run the checks through the check engine (CheckEngine.run_checks, builtin:run_checks@1), "
        "which orders them (F72); a new kind, phase or order goes into dmw.data.checks",
        CHECK_ORDER.sites,
    ),
)

