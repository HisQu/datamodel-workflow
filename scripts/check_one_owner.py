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

One rule of the kernel's references (C1-01), over the server's code (`server/src/dmw`):

- `version-reference`: only `dmw.kernel.refs` (the text forms) and `dmw.kernel.reference_texts`
  (the field types built on them) read a version reference, `<id>@<object id>`. What counts as
  a site is in `scripts/one_owner_python.py`.

One rule of the gate's Docker resources (batch 19, F61), over the scripts, the server and its
tests, the connector's packaging and the tools:

- `docker-labels`: only `scripts/docker_labels.py` decides the labels of a container, volume or
  network DMW creates. What counts as a site is in `scripts/one_owner_docker.py`.
- `docker-command`: only `scripts/docker_command.py` runs a script's Docker command, within a
  deadline that kills it with what it started (M7). Its sites are there too.

Today's sites are listed in `scripts/one_owner_baseline.toml`, each with a reason; a listed file may
not gain sites, and the list only shrinks. Test files are not checked, except by `docker-labels`,
whose root names them: a test's containers share the gate's host. The workflow design's four reuse
rules are in `one_owner_reuse.py`, the web app's six workspace rules (WA-13) in
`one_owner_web.py`. Run from the repository root (`just check-one-owner`); `--root`
checks another folder, which the check's own test uses. Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import sys
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final

from one_owner_docker import docker_command_sites, docker_label_sites
from one_owner_python import PYTHON_REGEX_CALLS, version_reference_sites
from one_owner_reuse import REUSE_RULES
from one_owner_server import SERVER_RULES
from one_owner_sources import code_lines
from one_owner_web import WEB_RULES
from ratchet_baseline import Baseline, Baselined, compare

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

BASELINE_FILE: Final = Path(__file__).with_name("one_owner_baseline.toml")
SKIPPED_DIRECTORIES: Final = frozenset(
    {".git", ".local", ".venv", "node_modules", "__pycache__", "dist", "generated", "tests", "test"}
)
_TEST_FILE: Final = re.compile(r"\.test\.[cm]?[jt]sx?$")

_WHOLE_ENVIRONMENT: Final = re.compile(r"\bprocess\.env\b(?!\s*(?:\[|\??\.))")
# The word, also right after a regex escape such as `\b` or `\s`.
_SERVICE_WORD: Final = re.compile(r"(?:(?<![A-Za-z])|(?<=\\[A-Za-z]))service(?![A-Za-z])", re.IGNORECASE)
_REGEX_LITERAL: Final = re.compile(r"(?<![\w)\]\"'`])/((?:[^/\\\n\[]|\\.|\[(?:[^\]\\\n]|\\.)*\])+)/[dgimsuy]*")
_REGEX_CONSTRUCTOR: Final = re.compile(r"\bRegExp\(\s*([\"'`])((?:[^\\]|\\.)*?)\1")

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



@dataclass(frozen=True, slots=True)
class Rule:
    name: str
    roots: tuple[str, ...]
    owners: tuple[str, ...]
    fix: str
    sites: Callable[[Path], Iterator[int]]


def whole_environment_sites(path: Path) -> Iterator[int]:
    if path.suffix == ".ts":
        yield from (number for number, line in code_lines(path) if _WHOLE_ENVIRONMENT.search(line))


def service_pattern_sites(path: Path) -> Iterator[int]:
    if path.suffix == ".py":
        yield from _python_service_sites(path)
    elif path.suffix in {".ts", ".tsx", ".mjs"}:
        for number, line in code_lines(path):
            bodies = [match[1] for match in _REGEX_LITERAL.finditer(line)]
            bodies += [match[2] for match in _REGEX_CONSTRUCTOR.finditer(line)]
            if any(_SERVICE_WORD.search(body) for body in bodies):
                yield number


def _python_service_sites(path: Path) -> Iterator[int]:
    try:
        tree = ast.parse(path.read_bytes(), filename=str(path))
    except SyntaxError:
        return  # No guard in a file Python can't read; the server's lint owns its syntax.
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value == "SERVICE":  # a keyword list; lower case is ordinary text
                yield node.lineno
        elif isinstance(node, ast.Call):
            function = node.func
            name = function.attr if isinstance(function, ast.Attribute) else ""
            patterns = [node.args[0]] if name in PYTHON_REGEX_CALLS and node.args else []
            patterns += [keyword.value for keyword in node.keywords if keyword.arg == "pattern"]
            if any(
                isinstance(pattern, ast.Constant)
                and isinstance(pattern.value, str)
                and _SERVICE_WORD.search(pattern.value)
                for pattern in patterns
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
            # Renamed classes' old IRIs, which stored versions keep and the ontology no
            # longer declares (audit Q03, Q10).
            "server/src/dmw/content/process/graph/renamed_classes.py",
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
    Rule(
        name="docker-labels",
        roots=("scripts", "server/src", "server/tests", "connector/packaging", "tools"),
        owners=("scripts/docker_labels.py",),
        fix=(
            "label it in the function that builds the command, with docker_labels.label_arguments "
            "(owned(<owner>), or the gate run's labels in the gate): inside a gate run a "
            "resource without the run's labels stops a declared step (F61) and escapes the "
            "gate's cleanup"
        ),
        sites=docker_label_sites,
    ),
    Rule(
        name="docker-command",
        roots=("scripts",),
        owners=("scripts/docker_command.py",),
        fix=(
            "run it with docker_command.run_docker: its deadline kills the command and every "
            "process it started, and DockerUnanswered names it; a Docker that stops answering "
            "otherwise holds its caller for good"
        ),
        sites=docker_command_sites,
    ),
    *(Rule(*rule) for rule in (*WEB_RULES, *SERVER_RULES, *REUSE_RULES)),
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
    entries = Baseline(path, "sites", ("rule", "path"), "count").entries
    return Counter({(key[0], key[1]): entry.count for key, entry in entries.items()})


def problems(found: dict[tuple[str, str], list[int]], baseline: Counter[tuple[str, str]]) -> list[str]:
    fixes = {rule.name: rule.fix for rule in RULES}
    changes = compare(
        {key: len(lines) for key, lines in found.items()},
        {key: Baselined(count, "") for key, count in baseline.items()},
    )
    result: list[str] = []
    for change in sorted(changes, key=lambda change: (change.key not in found, change.key)):
        rule, path = change.key
        listed = change.before or 0
        if change.after > listed:
            where = ", ".join(f"{path}:{line}" for line in found[rule, path])
            result.append(f"[{rule}] {where}: {fixes[rule]} (baseline allows {listed}).")
        elif (rule, path) in found:
            result.append(
                f"[{rule}] {path}: {change.after} site(s), the baseline lists {listed}. "
                "Lower it in scripts/one_owner_baseline.toml."
            )
        else:
            result.append(
                f"[{rule}] {path}: listed in the baseline but clean. Remove it from "
                "scripts/one_owner_baseline.toml."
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
