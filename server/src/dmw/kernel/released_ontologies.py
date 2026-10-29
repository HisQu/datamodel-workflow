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
ODK marks an edit file (W-12, DR-B-01; built provisionally, awaiting acceptance): the entry
keeps the last release's version and digest and names the coming release as a SemVer
pre-release, `development = "1.2.0-dev"`, which the file's `owl:versionInfo` then says. Only
then are bytes that differ from the release read, as that pre-release. Every record cites the
exact bytes, `dmw-process 1.2.0-dev+<sha12>` (`citation`). Johannes's release commit sets the
new version and digest and removes the pre-release (F29, V14).
"""

from __future__ import annotations

import hashlib
import tomllib
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.errors import DmwError, ErrorCode

RELEASE_RECORD: Final = "released-ontologies.toml"
_CITED_DIGITS: Final = 12
"""Hex digits of the SHA-256 a citation carries, as Git's short IDs."""


class _ReleaseEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    file: str = Field(min_length=1)
    """Its path in the `dmw` package, read without importing the package that holds it, so
    the kernel's own reader depends on no module above it."""
    name: str = Field(min_length=1)
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    """The last release."""
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    """The last release's SHA-256."""
    released_from: str = Field(min_length=1)
    development: str | None = Field(
        default=None, pattern=r"^[0-9]+\.[0-9]+\.[0-9]+-[0-9A-Za-z.-]+$"
    )
    """The coming release as a SemVer pre-release, such as `1.2.0-dev`, while the file
    differs from the last release; `None` while it is that release."""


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
        """The exact bytes, as records cite them: `dmw-process 1.2.0-dev+1a51772e41fb`
        (SemVer build metadata)."""
        return f"{self.release} {self.version}+{self.sha256[:_CITED_DIGITS]}"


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
    digest = hashlib.sha256(turtle).hexdigest()
    if digest == entry.sha256:
        version = entry.version
    elif entry.development is not None:
        version = entry.development
    else:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            f"The shipped {entry.file} is not the release {entry.version} of {entry.name}: "
            "its SHA-256 differs from the release record, which names no pre-release "
            "(`development`) for a file changed after it.",
            details={"file": entry.file, "expected_sha256": entry.sha256, "sha256": digest},
        )
    return ReleasedOntology(
        release=release,
        name=entry.name,
        version=version,
        sha256=digest,
        released_from=entry.released_from,
        turtle=turtle,
    )
