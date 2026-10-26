"""Where a proposed corpus import came from (Q-30, FR-VERSION-3, NFR-16).

A Workflow's tool step can propose documents for its Thread's corpus. The proposal is a
change set of the corpus, and its record keeps what the documents rest on: the source
files the tool read (by SHA-256; the files themselves stay on the host's PC), the exact
tool version and the environment it ran in, and the Thread entry that holds the run. Who
approved it is the change set's merge entry. The same facts are written into the import
commit's message, so the corpus repository carries them too.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from dmw.content.corpus.import_input import ImportMode
    from dmw.content.corpus.seed_source import SeedSource

CORPUS_CURATION_KIND: Final = "corpus"
"""The item kind name of a corpus in curator assignments: whoever curates it merges the
imports proposed for it. Module A stores the name and never reads it."""


@dataclass(frozen=True, slots=True)
class ImportedSourceFile:
    """A file a tool read to make the documents."""

    input: str
    """The tool input it was given as."""
    path: str
    """Relative to the host's workspace."""
    sha256: str
    """`sha256:` of its bytes."""
    size_bytes: int


@dataclass(frozen=True, slots=True)
class SourceVersionChange:
    """The hosted source commits an import converted (M3-1): `old` is the commit of the
    corpus's last merged import from this source, `new` the one converted now. Both are the
    server's facts, never a tool's claim."""

    source_id: str | None
    old: str | None
    new: str
    seed: SeedSource | None = None
    """Additive seed evidence; no hosted ID until repository and commit are matched.
    Built provisionally, awaiting acceptance (ADR-0027)."""


@dataclass(frozen=True, slots=True)
class CorpusImportProvenance:
    tool: str
    """The tool's `VersionRef`."""
    runtime: str
    """The runtime and its version, as the connector reported it: `python 3.13.5`."""
    environment_digest: str | None
    """A Python tool's locked environment (`sha256:` of its lock file)."""
    source_files: tuple[ImportedSourceFile, ...]
    import_sha256: str
    """`sha256:` of the JSON Lines file the tool made."""
    mode: ImportMode
    source_version: SourceVersionChange | None = None
    """Set when the tool read a hosted source version (processes.md P-6)."""

    def commit_message_lines(self) -> tuple[str, ...]:
        """The provenance as lines of the import commit's message."""
        environment = (
            "" if self.environment_digest is None else f", environment {self.environment_digest}"
        )
        return (
            *(
                f"Source: {source.path} ({source.sha256}, {source.size_bytes} bytes)"
                for source in self.source_files
            ),
            f"Tool: {self.tool} ({self.runtime}{environment})",
            f"Import: {self.import_sha256}, mode {self.mode.value}",
            *(
                ()
                if self.source_version is None
                else (
                    f"Source version: {self.source_version.source_id or 'unmatched repository'}"
                    f"@{self.source_version.new}"
                    f" (last imported: {self.source_version.old or 'none'})",
                )
            ),
            *(
                (f"Seed source: {self.source_version.seed.model_dump_json()}",)
                if self.source_version is not None and self.source_version.seed is not None
                else ()
            ),
        )
