"""The DMW process vocabulary file (process-governance.md PG-1): it parses, owns one fixed
namespace, and refuses terms it does not declare; no code or seed names a term it does not
declare (V15)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

import pytest

from dmw.content.process.graph.vocabulary import (
    DMWP,
    PROCESS_NAMESPACE,
    PROCESS_VOCABULARY_VERSION,
)
from dmw.kernel.errors import DmwError

REPOSITORY: Final = Path(__file__).resolve().parents[5]
_CURRENT: Final = (
    "server/src",
    "server/seed",
    "frontend/src",
    "connector/src",
    "tools",
    "scripts",
)
_SKIPPED_FOLDERS: Final = frozenset(
    {"node_modules", ".venv", "__pycache__", "dist", "history", "generated", "upgrades"}
)
"""History stays as it was pinned (`seed/library/history`), and the first-start upgrade holds
the old names as the input of its rewrite; both are left out (V15)."""
_TEXT_SUFFIXES: Final = frozenset({".py", ".ts", ".tsx", ".mjs", ".json", ".ttl", ".md", ".rq"})
_NAMED_TERM: Final = re.compile(
    r"(?:dmwp:|" + re.escape(PROCESS_NAMESPACE) + r")([A-Za-z][A-Za-z0-9]*)"
)


def test_the_namespace_is_fixed_and_not_under_an_installation_base() -> None:
    assert PROCESS_NAMESPACE == "https://w3id.org/hisqu/dmw/process#"
    assert f"@prefix dmwp: <{PROCESS_NAMESPACE}> ." in DMWP.turtle.decode()


def test_the_file_names_its_version_and_only_a_release_has_a_version_iri() -> None:
    """W-12: between releases the file is a pre-release with no version IRI; records cite
    its version and digest."""
    text = DMWP.turtle.decode()
    assert PROCESS_VOCABULARY_VERSION.startswith(f"dmw-process {DMWP.version}+")
    assert f'owl:versionInfo "{DMWP.version}"' in text
    release_iri = f"owl:versionIRI <https://w3id.org/hisqu/dmw/process/{DMWP.version}>"
    expected = [] if "-" in DMWP.version else [release_iri]
    assert re.findall(r"owl:versionIRI <[^>]*>", text) == expected


def test_a_declared_term_is_an_iri_in_the_namespace() -> None:
    assert DMWP.term("usesDefinition").value == f"{PROCESS_NAMESPACE}usesDefinition"


@pytest.mark.parametrize(
    "old", ["Step", "StepUse", "Port", "ModelRoute", "runs", "Text", "Boolean"]
)
def test_release_2_names_are_gone(old: str) -> None:
    """V15: 3.0.0 has no old names, so nothing can write one."""
    with pytest.raises(DmwError):
        DMWP.term(old)


def test_an_undeclared_term_is_refused() -> None:
    with pytest.raises(DmwError):
        DMWP.term("usesPromt")


def test_no_term_is_reserved_for_unbuilt_work() -> None:
    """V22: a term enters the ontology when its format is built, so none is reserved."""
    assert DMWP.reserved == {}
    assert DMWP.abstract <= DMWP.declared


def test_no_code_or_seed_names_a_term_the_vocabulary_does_not_declare() -> None:
    """V15: 3.0.0 has no old names, and nothing current names one. Tests are fixtures."""
    found: list[str] = []
    for root in _CURRENT:
        for path in sorted((REPOSITORY / root).rglob("*")):
            if (
                path.suffix not in _TEXT_SUFFIXES
                or not path.is_file()
                or _SKIPPED_FOLDERS & set(path.relative_to(REPOSITORY).parts)
                or re.search(r"\.test\.[cm]?[jt]sx?$", path.name)
            ):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            where = path.relative_to(REPOSITORY).as_posix()
            found.extend(
                f"{where}:{number} {name}"
                for number, line in enumerate(text.splitlines(), 1)
                for name in _NAMED_TERM.findall(line)
                if name not in DMWP.declared
            )
    assert found == []
