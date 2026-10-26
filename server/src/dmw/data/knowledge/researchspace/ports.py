"""The two ports of publishing to ResearchSpace (K-13).

`PublishingRules` reads which projects publish, a rule module A owns.
`ResearchSpaceConfigurator` turns a project's live release into its pages and composes the
installation's app; its first adapter runs the reviewed tool `tools/researchspace-config`.
`ResearchSpaceRuntime` is the one narrow seam to the running ResearchSpace: make it use a
configuration, and say how it is. Who starts and supervises the stack is F9; its supervisor
implements this port later.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum, unique
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


@dataclass(frozen=True, slots=True, kw_only=True)
class ReleaseInput:
    """What one project's pages are generated from: its live release."""

    project_key: str
    """The project's ID, which names its folder and its pages' IRIs."""
    publication: str
    """The dataset version's IRI: the pages read only its graphs."""
    package: bytes
    """The version's canonical N-Quads package."""
    model_graphs: tuple[str, ...]
    shapes: tuple[tuple[str, Path], ...]
    """Separately supplied shapes graphs: IRI and file (M3-9-G2)."""


@dataclass(frozen=True, slots=True)
class ProjectFolder:
    project_key: str
    directory: Path


@dataclass(frozen=True, slots=True)
class ConfigurationGraph:
    """One configuration graph ResearchSpace reads from its store, as N-Triples."""

    graph: str
    n_triples: Path


@dataclass(frozen=True, slots=True, kw_only=True)
class Configuration:
    """The composed app: its files are written where ResearchSpace reads them; its
    configuration graphs still have to reach ResearchSpace's store."""

    digest: str
    """`sha256:…` of its templates, label settings and configuration graphs."""
    projects: tuple[str, ...]
    install: tuple[ConfigurationGraph, ...]
    remove: tuple[str, ...]
    """Configuration graphs an earlier app had and this one has not."""


class ResearchSpaceConfigurator(Protocol):
    async def generate(self, release: ReleaseInput) -> ProjectFolder:
        """Regenerate one project's pages, forms and search into a staged folder; it
        becomes the project's folder by `promote`, once ResearchSpace uses it."""
        ...

    def folder_of(self, project_key: str) -> ProjectFolder | None:
        """The project's live folder, if it has one."""
        ...

    async def promote(self, staged: ProjectFolder) -> ProjectFolder: ...

    async def discard(self, staged: ProjectFolder) -> None: ...

    async def compose(self, folders: Sequence[ProjectFolder]) -> Configuration:
        """Write the app of these projects. Two projects that would install different
        pages for one resource are `researchspace_projects_conflict`, and nothing is
        written."""
        ...


class PublishingRules(Protocol):
    """Module A's project rule `publish_to_researchspace` (accounts.md ST-1), which module A
    alone records; module D applies it."""

    async def publishes(self, project_id: str) -> bool: ...

    async def publishing_projects(self) -> frozenset[str]:
        """Every project whose rule is on now."""
        ...


@unique
class RuntimeStatus(StrEnum):
    RUNNING = "running"
    STOPPED = "stopped"
    UNREACHABLE = "unreachable"
    """Its supervisor or engine does not answer."""


class ResearchSpaceRuntime(Protocol):
    async def apply_configuration(self, configuration: Configuration) -> None:
        """Make ResearchSpace use the configuration: install its configuration graphs and
        reload. Returns once ResearchSpace answers again; `researchspace_unavailable` if it
        cannot be done or the wait ends."""
        ...

    async def status(self) -> RuntimeStatus: ...
