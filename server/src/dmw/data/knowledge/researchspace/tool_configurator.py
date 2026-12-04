"""`ResearchSpaceConfigurator` over the installation's ResearchSpace configuration tool (K-13):
its `generate` per project and its `compose` for the installation. The tool keeps its own
environment (rdflib); DMW passes it files and reads its JSON answer."""

from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final, final

from dmw.data.knowledge.researchspace.commands import run_command
from dmw.data.knowledge.researchspace.ports import (
    Configuration,
    ConfigurationGraph,
    ProjectFolder,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.researchspace.ports import ReleaseInput
    from dmw.kernel.config import ResearchSpaceSettings

_CONFLICT_EXIT: Final = 3
"""`dmw_researchspace.compose`: two projects would install different pages for a resource."""


@final
class ToolConfigurator:
    __slots__ = ("_settings",)

    def __init__(self, settings: ResearchSpaceSettings) -> None:
        self._settings = settings

    def _project_directory(self, project_key: str) -> Path:
        return (self._settings.configuration_directory / "projects" / project_key).resolve()

    def folder_of(self, project_key: str) -> ProjectFolder | None:
        directory = self._project_directory(project_key)
        return (
            ProjectFolder(project_key, directory)
            if (directory / "manifest.json").exists()
            else None
        )

    async def promote(self, staged: ProjectFolder) -> ProjectFolder:
        live = self._project_directory(staged.project_key)

        def replace() -> None:
            shutil.rmtree(live, ignore_errors=True)
            staged.directory.rename(live)

        await asyncio.to_thread(replace)
        return ProjectFolder(staged.project_key, live)

    async def discard(self, staged: ProjectFolder) -> None:
        await asyncio.to_thread(shutil.rmtree, staged.directory, ignore_errors=True)

    async def generate(self, release: ReleaseInput) -> ProjectFolder:
        settings = self._settings
        output = self._project_directory(release.project_key).with_suffix(".staged")
        await asyncio.to_thread(shutil.rmtree, output, ignore_errors=True)
        with tempfile.TemporaryDirectory(prefix="dmw-researchspace-") as scratch:
            package = Path(scratch) / "release.nq"
            await asyncio.to_thread(package.write_bytes, release.package)
            labels = Path(scratch) / "labels.toml"
            labels.write_text(
                f"label_predicates = {compact_json_text(list(settings.label_predicates))}\n"
                f"ui_languages = {compact_json_text(list(settings.ui_languages))}\n",
                encoding="utf-8",
            )
            command = [
                *settings.tool_command,
                "dmw_researchspace.generate",
                "--release",
                str(package),
                "--config",
                str(labels),
                "--publication",
                release.publication,
                "--project-key",
                release.project_key,
                "--output",
                str(output),
            ]
            for graph in release.model_graphs:
                command += ["--model-graph", graph]
            for graph, file in release.shapes:
                command += ["--shapes-file", graph, str(file.resolve())]
            if settings.dmw_origin:
                command += ["--dmw-origin", settings.dmw_origin]
            result = await run_command(
                command, step="generate", timeout_seconds=settings.timeout_seconds
            )
        if result.exit_code != 0:
            raise DmwError(
                ErrorCode.RESEARCHSPACE_CONFIGURATION_FAILED,
                "ResearchSpace's pages could not be generated from this release.",
                details={"step": "generate", "tool": result.last_lines},
            )
        return ProjectFolder(release.project_key, output)

    async def compose(self, folders: Sequence[ProjectFolder]) -> Configuration:
        settings = self._settings
        installed = settings.installed_directory.resolve()
        result = await run_command(
            [
                *settings.tool_command,
                "dmw_researchspace.compose",
                "--output",
                str(installed),
                *(str(folder.directory) for folder in folders),
            ],
            step="compose",
            timeout_seconds=settings.timeout_seconds,
        )
        if result.exit_code == _CONFLICT_EXIT:
            conflict = json.loads(result.stdout)
            raise DmwError(
                ErrorCode.RESEARCHSPACE_PROJECTS_CONFLICT,
                "Another project already publishes pages for some of the same resources in "
                "ResearchSpace; one ResearchSpace cannot show both yet.",
                details={
                    "resources": [str(item) for item in conflict["resources"][:50]],
                    "projects": [str(item) for item in conflict["projects"]],
                },
            )
        if result.exit_code != 0:
            raise DmwError(
                ErrorCode.RESEARCHSPACE_CONFIGURATION_FAILED,
                "ResearchSpace's configuration could not be composed.",
                details={"step": "compose", "tool": result.last_lines},
            )
        manifest = json.loads(result.stdout)
        folder = installed / "install"
        listing = json.loads(await asyncio.to_thread((folder / "graphs.json").read_text, "utf-8"))
        return Configuration(
            digest=str(manifest["configuration_digest"]),
            projects=tuple(str(project["key"]) for project in manifest["projects"]),
            install=tuple(
                ConfigurationGraph(str(entry["graph"]), folder / Path(str(entry["file"])).name)
                for entry in listing["install"]
            ),
            remove=tuple(str(graph) for graph in listing["remove"]),
        )
