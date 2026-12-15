"""W-01's server ownership patterns; check_one_owner owns traversal and baseline policy.

Line patterns carry the original ratchet's deliberately narrow syntactic witnesses.
Write routes are inventoried, including step adapters: ADR-0026-D6 requires each write
to act through a step command or have a reason, and syntax alone cannot prove delegation.
`value-kind-fit` (ADR-0043, its Consequences): only `declarations/fitting.py` decides whether
an input takes what it is given; a set of value kinds compared elsewhere in the process code
decides a fit a second way. The witness is syntactic and conservative: it counts every such
comparison, whatever it decides, so a format rule over kinds is a site too and stays in the
baseline with its reason.
"""

from __future__ import annotations

import ast
import re
import tomllib
from collections import Counter
from functools import cache
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    type Sites = Callable[[Path], Iterator[int]]


def _lines(pattern: str) -> Sites:
    compiled = re.compile(pattern)

    def sites(path: Path) -> Iterator[int]:
        if path.suffix == ".py":
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if not line.lstrip().startswith("#") and compiled.search(line):
                    yield number

    return sites


def _tree(path: Path) -> ast.Module | None:
    if path.suffix != ".py":
        return None
    try:
        return ast.parse(path.read_bytes(), filename=str(path))
    except SyntaxError:
        return None  # The server's syntax checks own malformed Python.


def corpus_paging_sites(path: Path) -> Iterator[int]:
    """A list_documents call in a loop or comprehension, counted once per source line."""
    tree = _tree(path)
    loops: tuple[type[ast.AST], ...] = (ast.For, ast.AsyncFor, ast.While)
    loops += (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
    lines = (
        {
            node.lineno
            for loop in ast.walk(tree)
            if isinstance(loop, loops)
            for node in ast.walk(loop)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "list_documents"
        }
        if tree is not None
        else set()
    )
    yield from sorted(lines)


@cache
def _setting_names(repository: Path) -> frozenset[str]:
    defaults = repository / "server/src/dmw/kernel/configuration_defaults.toml"

    def paths(table: dict[str, object], prefix: str = "") -> Iterator[tuple[str, str]]:
        for key, value in table.items():
            if isinstance(value, dict):
                yield from paths(value, prefix + key.upper() + "_")
            else:
                yield key.upper(), prefix + key.upper()

    found = list(paths(tomllib.loads(defaults.read_text(encoding="utf-8"))))
    shared = Counter(leaf for leaf, _ in found)
    # A leaf alone names its setting only when no other setting shares it and it has three
    # words or more; generic ones (PATH, ENABLED, CLIENT_ID, TIMEOUT_SECONDS) need the full path.
    alone = {leaf for leaf, _ in found if shared[leaf] == 1 and leaf.count("_") >= 2}
    return frozenset(alone | {path for _, path in found})


_UPPER_CONSTANT: Final = re.compile(
    r"^\s*(?:export\s+)?(?:const\s+)?([A-Z][A-Z0-9_]*)"
    r"\s*(?::[^=]+)?=",
    re.MULTILINE,
)


def config_default_copy_sites(path: Path) -> Iterator[int]:
    if path.suffix not in {".py", ".ts", ".tsx", ".mjs"}:
        return
    repository = next(
        (
            folder
            for folder in path.parents
            if (folder / "server/src/dmw/kernel/configuration_defaults.toml").is_file()
        ),
        None,
    )
    if repository is not None:
        names = _setting_names(repository)
        text = path.read_text(encoding="utf-8")
        for match in _UPPER_CONSTANT.finditer(text):
            if match[1] in names:
                yield text.count("\n", 0, match.start(1)) + 1


def sidecar_write_sites(path: Path) -> Iterator[int]:
    tree = _tree(path)
    if tree is None:
        return
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        # `Path.replace(target)` takes one argument, by position or as `target=`; `str.replace`
        # two, and `datetime.replace` other keywords.
        one_target = (
            len(node.args) == 1 and not node.keywords and not isinstance(node.args[0], ast.Starred)
        ) or (not node.args and [keyword.arg for keyword in node.keywords] == ["target"])
        replace = node.func.attr == "replace" and (
            one_target or getattr(node.func.value, "id", None) == "os"
        )
        if node.func.attr == "write_bytes" or replace:
            yield node.lineno


_SET_METHODS: Final = frozenset({"isdisjoint", "issubset", "issuperset"})
_ORDER: Final = (ast.Lt, ast.LtE, ast.Gt, ast.GtE)


def _reads_kinds(node: ast.AST) -> bool:
    """Whether an expression reads value kinds: something named `accepts`, or with `kind`."""
    for part in ast.walk(node):
        name = part.attr if isinstance(part, ast.Attribute) else getattr(part, "id", None)
        if isinstance(name, str) and (name == "accepts" or "kind" in name):
            return True
    return False


def _is_set(node: ast.AST) -> bool:
    return isinstance(node, ast.Set | ast.SetComp) or (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"set", "frozenset"}
    )


def kind_set_fit_sites(path: Path) -> Iterator[int]:
    """A set of value kinds compared, which decides a fit: by `isdisjoint`, `issubset` or
    `issuperset`, or by an order operator with a set operand, where a side reads kinds."""
    tree = _tree(path)
    if tree is None:
        return
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in _SET_METHODS and _reads_kinds(node):
                lines.add(node.lineno)
        elif isinstance(node, ast.Compare) and any(isinstance(op, _ORDER) for op in node.ops):
            operands = (node.left, *node.comparators)
            if any(map(_is_set, operands)) and any(map(_reads_kinds, operands)):
                lines.add(node.lineno)
    yield from sorted(lines)


_WRITE_METHODS: Final = {"post", "put", "patch", "delete"}


def write_route_sites(path: Path) -> Iterator[int]:
    tree = _tree(path)
    if tree is not None:
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and any(
                isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and (
                    decorator.func.attr in _WRITE_METHODS
                    or (
                        decorator.func.attr == "api_route"
                        and any(
                            isinstance(value, ast.Constant)
                            and isinstance(value.value, str)
                            and value.value.lower() in _WRITE_METHODS
                            for keyword in decorator.keywords
                            if keyword.arg == "methods"
                            for value in ast.walk(keyword.value)
                        )
                    )
                )
                for decorator in node.decorator_list
            ):
                yield node.lineno


_HTTP_CLIENT_MODULES: Final = frozenset({"http.client", "urllib.request"})
_HTTP_CLIENT_PACKAGES: Final = frozenset({"httpx", "httpx2", "requests", "aiohttp", "urllib3"})


def _http_client_module(name: str) -> bool:
    return name in _HTTP_CLIENT_MODULES or name.split(".", maxsplit=1)[0] in _HTTP_CLIENT_PACKAGES


def outward_http_sites(path: Path) -> Iterator[int]:
    """An HTTP client imported in any form (`from http import (client)` over several lines
    too), or `urllib.request.…` used, outside the kernel's outward HTTP client."""
    tree = _tree(path)
    if tree is None:
        return
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(_http_client_module(alias.name) for alias in node.names):
                lines.add(node.lineno)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            if _http_client_module(node.module) or any(
                _http_client_module(f"{node.module}.{alias.name}") for alias in node.names
            ):
                lines.add(node.lineno)
        elif (
            isinstance(node, ast.Attribute)
            and node.attr == "request"
            and isinstance(node.value, ast.Name)
            and node.value.id == "urllib"
        ):
            lines.add(node.lineno)
    yield from sorted(lines)


# These tuples become the check's existing Rule type; there is no parallel runner.
SERVER_RULES: Final = (
    (
        "check-admission",
        ("server/src",),
        ("server/src/dmw/threads/services/output_checks/",),
        "admit an output through services/output_checks/ (S-03)",
        _lines(
            r"\b(?:model_problems|cannot_run_reason)\(|\bcannot_run_reason\s*\.\s*is_transient\b"
        ),
    ),
    (
        "merged-history",
        ("server/src",),
        (
            "server/src/dmw/content/versioning/",
            "server/src/dmw/content/services/project/project_content.py",
            "server/src/dmw/content/services/change_sets/collection_versions.py",
        ),
        "read merged versions through the project-content or version-listing service (CP-12)",
        _lines(r"\bfirst_parent_history\("),
    ),
    (
        "scope-grammar",
        ("server/src",),
        ("server/src/dmw/content/",),
        "ask B to resolve the source scope; only B reads the scope variants (CP-13)",
        _lines(
            r"\b(?:Corpus|Documents|Except|Intersection|Items|Metadata|SegmentRefs|Segments|Terms|Union)Scope\b"
        ),
    ),
    (
        "corpus-paging",
        ("server/src/dmw/api",),
        (),
        "ask the corpus owner for what you need in one call; never page a corpus in a loop",
        corpus_paging_sites,
    ),
    (
        "config-default-copy",
        ("tools", "frontend/src", "connector/src"),
        (),
        "read the setting from configuration_defaults.toml through the server (C-07, X-09)",
        config_default_copy_sites,
    ),
    (
        "sidecar-write",
        ("server/src/dmw/content/git_host",),
        ("server/src/dmw/content/git_host/sidecars.py",),
        "write a git host sidecar through one persistence helper (CP-17)",
        sidecar_write_sites,
    ),
    (
        "seed-dynamic-import",
        ("server/seed",),
        (),
        "a seed is data; load its code through the server's own loader (C-09)",
        _lines(r"\bspec_from_file_location\("),
    ),
    (
        "write-route",
        ("server/src/dmw/api/routes/content", "server/src/dmw/api/routes/data"),
        # Owns its writes (the orchestrator, 19 Nov, provisional): problem reports are written
        # outside any Run, on the installation's DMW project, by any signed-in person; they have
        # no subject step (ADR-0026-D6 does not reach them).
        # Reading rounds' verdicts (reading-verdicts, provisional, awaiting acceptance) are each
        # annotator's own records beside the results: they decide no result and answer no step.
        # So are the items a reader sends to the lead (provisional); the lead's rerun of them
        # writes through module C's own fork, attach and talk, as the Thread routes do.
        (
            "server/src/dmw/api/routes/content/reviews/problem_reports.py",
            "server/src/dmw/api/routes/data/reading_rounds.py",
            "server/src/dmw/api/routes/data/round_reruns.py",
        ),
        "act through the step command (ADR-0026-D6), or list why the route writes beside it",
        write_route_sites,
    ),
    (
        "outward-http",
        ("server/src",),
        ("server/src/dmw/kernel/provider_http.py",),
        "send through dmw.kernel.provider_http (its time limit, user agent, no redirects, "
        "bounded body); map its statuses and NoAnswer to your own error",
        outward_http_sites,
    ),
    (
        "value-kind-fit",
        ("server/src/dmw/content/process",),
        ("server/src/dmw/content/process/declarations/fitting.py",),
        "ask declarations/fitting.py whether an input takes what it is given (ADR-0032 D7, "
        "ADR-0043 D6); never compare sets of value kinds",
        kind_set_fit_sites,
    ),
)
