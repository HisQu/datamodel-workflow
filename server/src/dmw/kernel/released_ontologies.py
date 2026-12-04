"""The ontologies DMW ships as released files: the DMW process ontology and the DMW terms
(J-15 a, built provisionally, awaiting acceptance). Pure.

`released-ontologies.toml` beside this module names each release: its package file, name,
version and SHA-256. The file is developed and released in the DMW project "DMW process
ontology"; the server ships it unchanged. This is the one reader of those files: the server's
own readers (`dmw_terms.py`, content's `vocabulary.py`) and the seeds all take their bytes
from here, so a file whose digest differs from its release is never read as it. Seeds load a
release by name: the DMW library as its core (`graph: process`), the development project as
its draft (`graph: model`). The kernel holds it because the DMW terms are the kernel's.

Between releases a file changes with DMW (rule:ontology-moves-with-dmw), so it is marked as
ODK marks an edit file (W-12, DR-B-01; accepted by Johannes on 29 Oct, `190c0e37f`). The file owns
its version: its `owl:versionInfo` names the coming release as a SemVer pre-release, such as
`1.2.0-dev`, and only then are bytes that differ from the release read, as that pre-release.
The entry names the last release and its digest, nothing else. Every record cites the exact
bytes, `dmw-process 1.2.0-dev+<sha12>` (`citation`). Johannes's release commit removes the
suffix and records the new version and digest (F29, V14).
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

RELEASE_RECORD: Final = "released-ontologies.toml"
_CITED_DIGITS: Final = 12
"""Hex digits of the SHA-256 a citation carries, as Git's short IDs."""
_VERSION_INFO: Final = re.compile(
    rb'(?:owl:versionInfo|<http://www\.w3\.org/2002/07/owl#versionInfo>)\s+"([^"]+)"'
)
"""Each `owl:versionInfo` statement of a shipped file, in either spelling. The kernel reads no
Turtle otherwise (pyoxigraph stays in content and data); a test parses each shipped file and
checks it names one version, the one read here."""
_NUMBER: Final = r"(?:0|[1-9][0-9]*)"
_RELEASE_TEXT: Final = rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}"
_IDENTIFIER: Final = rf"(?:{_NUMBER}|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
_PRE_RELEASE: Final = re.compile(rf"^{_RELEASE_TEXT}-{_IDENTIFIER}(?:\.{_IDENTIFIER})*$")
"""A SemVer 2.0 pre-release version, such as `1.2.0-dev` or `1.2.0-rc.1`."""


class _ReleaseEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    file: str = Field(min_length=1)
    """Its path in the `dmw` package, read without importing the package that holds it, so
    the kernel's own reader depends on no module above it."""
    name: str = Field(min_length=1)
    version: str = Field(pattern=rf"^{_RELEASE_TEXT}$")
    """The last release."""
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    """The last release's SHA-256."""
    released_from: str = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class ReleasedOntology:
    release: str
    """Its name in the record, such as `dmw-process`."""
    name: str
    version: str
    """The file's version: the release, or the pre-release between releases."""
    sha256: str
    released_from: str
    turtle: bytes
    """The shipped file, byte for byte; its SHA-256 is `sha256`."""

    @property
    def citation(self) -> str:
        return cite(self.release, self.version, self.turtle)


def cite(name: str, version: str, turtle: bytes) -> str:
    """An ontology's exact bytes, as records cite them: `dmw-process 1.2.0-dev+1a51772e41fb`,
    its name, its `owl:versionInfo` and its SHA-256's first digits as SemVer build metadata
    (W-12, NFR-16). For a shipped file and a pinned module alike."""
    return f"{name} {version}+{hashlib.sha256(turtle).hexdigest()[:_CITED_DIGITS]}"


@cache
def released_ontologies() -> tuple[ReleasedOntology, ...]:
    """Every ontology in the record, each file its release or, marked so, the pre-release
    after it; `STORED_CONTENT_INVALID` naming a file that is neither."""
    record = tomllib.loads(resources.files(__package__).joinpath(RELEASE_RECORD).read_text())
    return tuple(
        _read(release, _ReleaseEntry.model_validate(entry)) for release, entry in record.items()
    )


def released_ontology(release: str) -> ReleasedOntology:
    """The release of this name; `RESOURCE_NOT_FOUND` if the record has none."""
    for found in released_ontologies():
        if found.release == release:
            return found
    raise DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        f"DMW ships no released ontology named {release!r}.",
        details={"resource_kind": "released_ontology", "release": release},
    )


def _read(release: str, entry: _ReleaseEntry) -> ReleasedOntology:
    turtle = resources.files("dmw").joinpath(*entry.file.split("/")).read_bytes()
    return _identify(release, entry, turtle)


def _identify(release: str, entry: _ReleaseEntry, turtle: bytes) -> ReleasedOntology:
    """Which version `turtle` is: the entry's release, if it is those bytes, or the
    pre-release after it that the file itself names; `STORED_CONTENT_INVALID` otherwise."""
    digest = hashlib.sha256(turtle).hexdigest()
    version = entry.version if digest == entry.sha256 else _pre_release(entry, turtle, digest)
    return ReleasedOntology(
        release=release,
        name=entry.name,
        version=version,
        sha256=digest,
        released_from=entry.released_from,
        turtle=turtle,
    )


def _pre_release(entry: _ReleaseEntry, turtle: bytes, digest: str) -> str:
    """The version a file changed after its release names: a pre-release of a later version."""
    named = [bytes(match).decode() for match in _VERSION_INFO.findall(turtle)]
    if len(named) == 1 and _PRE_RELEASE.match(named[0]) and _core(named[0]) > _core(entry.version):
        return named[0]
    major, minor, _patch = _core(entry.version)
    raise DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"The shipped {entry.file} is not the release {entry.version} of {entry.name}: its "
        "SHA-256 differs, and its owl:versionInfo names no pre-release of a later version, "
        f"such as {major}.{minor + 1}.0-dev (W-12).",
        details={
            "file": entry.file,
            "expected_sha256": entry.sha256,
            "sha256": digest,
            "version_info": ", ".join(named),
        },
    )


def _core(version: str) -> tuple[int, int, int]:
    """A version's major, minor and patch numbers, without its pre-release."""
    major, minor, patch = version.split("-", 1)[0].split(".")
    return int(major), int(minor), int(patch)
