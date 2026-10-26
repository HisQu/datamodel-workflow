"""Settings of knowledge data (module D)."""

from __future__ import annotations

import pathlib
from enum import StrEnum
from typing import Annotated, Final, Literal, Self

from pydantic import Field, PositiveInt, SecretStr, model_validator

from dmw.kernel.config.section import SettingsSection
from dmw.kernel.reference_texts import ProjectIdText


class ShaclEngineName(StrEnum):
    """Which library runs SHACL shapes (checks.md, SHACL engines). Every choice gives the
    same findings; the differential test holds them to that."""

    PYSHACL_RDFLIB = "pyshacl_rdflib"
    """pySHACL on rdflib graphs: pure Python, the reference."""
    PYSHACL_OXIGRAPH = "pyshacl_oxigraph"
    """pySHACL on an Oxigraph store: SPARQL runs natively."""
    RUDOF = "rudof"
    """rudof (Rust) for the shapes it runs faithfully, pySHACL on Oxigraph for the rest."""


class CheckSettings(SettingsSection):
    """The embedded check engine's limits. See docs/components/checks.md."""

    shacl_engine: ShaclEngineName

    maximum_input_triples: PositiveInt
    maximum_inferred_triples: PositiveInt
    maximum_run_seconds: PositiveInt
    maximum_query_solutions: PositiveInt
    maximum_findings_per_check: PositiveInt
    maximum_checks_per_run: PositiveInt
    """Checks one run may hold; a run asking for more runs none (`too_many_checks`)."""
    maximum_concurrent_runs: PositiveInt


class KnowledgeSettings(SettingsSection):
    """Extraction results, datasets and their store. See docs/components/knowledge-data.md."""

    store_directory: pathlib.Path
    provenance_mapping_file: str
    """A TOML file; empty means the mapping shipped with module D (K-3)."""
    project_provenance_mapping_files: dict[ProjectIdText, pathlib.Path]
    """Project IDs mapped to project-owned TOML files; other projects use the default."""
    maximum_listed_extractions: PositiveInt
    maximum_members_per_version: PositiveInt
    maximum_package_quads: PositiveInt
    maximum_query_characters: PositiveInt
    maximum_query_solutions: PositiveInt
    maximum_check_report_text_bytes: PositiveInt
    """A release's check report: its texts together (summaries, findings, reasons), as
    stored JSON."""
    maximum_check_report_bytes: PositiveInt
    """A release's check report as a whole, as the database stores it."""


class IdentifierSettings(SettingsSection):
    """The base of every IRI DMW issues (K-4, ADR-0012). Chosen once per installation."""

    iri_base: str = Field(pattern=r"^https?://[a-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~-]+)+$")
    """Scheme, host, optional port and at least one path segment, without a final slash.
    The server resolves every IRI under the path."""


_TARGET_ID_PATTERN: Final = r"^[a-z][a-z0-9_-]{0,62}$"


class GraphStoreTargetSettings(SettingsSection):
    """A SPARQL 1.1 Graph Store HTTP Protocol endpoint (NRESE, QLever, Oxigraph, Fuseki)."""

    id: str = Field(pattern=_TARGET_ID_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    kind: Literal["graph_store"]
    endpoint: str = Field(pattern=r"^https?://[^\s?#]+$")
    """The Graph Store URL without query; `?graph=<IRI>` is added per graph."""
    bearer_token: SecretStr
    """Sent as `Authorization: Bearer`; empty sends none. Never logged."""


class DirectoryTargetSettings(SettingsSection):
    """A directory that receives N-Quads and TriG files, for QLever's index build."""

    id: str = Field(pattern=_TARGET_ID_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    kind: Literal["directory"]
    directory: pathlib.Path


type ExportTargetSettings = Annotated[
    GraphStoreTargetSettings | DirectoryTargetSettings, Field(discriminator="kind")
]


class ExportSettings(SettingsSection):
    """Targets of the forward export (K-7). The file download needs none."""

    request_timeout_seconds: PositiveInt
    targets: tuple[ExportTargetSettings, ...]

    @model_validator(mode="after")
    def _target_ids_are_unique(self) -> Self:
        ids = [target.id for target in self.targets]
        if len(set(ids)) != len(ids):
            message = "export target ids must be unique"
            raise ValueError(message)
        return self


class CompanionAppDataSettings(SettingsSection):
    """What module D needs to turn one companion app's saves into proposals
    (companion-proposals.md CP-2). Its identity settings are under accounts."""

    app_id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")
    export_target: str
    """The export target the app reads; a save's publication must have a receipt there."""
    correction_workflow: str
    """`<item>@<commit>` of the library Workflow "Correct knowledge data"; empty keeps
    admitted corrections waiting for delivery."""
    correction_step: str
    """The key of its `review_output` step."""


class DataSettings(SettingsSection):
    """Knowledge data (module D)."""

    checks: CheckSettings
    knowledge: KnowledgeSettings
    identifiers: IdentifierSettings
    exports: ExportSettings
    companion_apps: tuple[CompanionAppDataSettings, ...]

    @model_validator(mode="after")
    def _companion_apps_name_export_targets(self) -> Self:
        targets = {target.id for target in self.exports.targets}
        ids = [app.app_id for app in self.companion_apps]
        if len(set(ids)) != len(ids):
            message = "companion app ids must be unique"
            raise ValueError(message)
        unknown = [app.app_id for app in self.companion_apps if app.export_target not in targets]
        if unknown:
            message = f"companion apps name unknown export targets: {', '.join(unknown)}"
            raise ValueError(message)
        return self
