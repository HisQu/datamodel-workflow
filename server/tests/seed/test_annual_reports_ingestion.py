"""The annual-reports seed's "Ingest a report" Workflow: a report goes into the corpus
through a reviewed Python tool and a curator, as items describe it, offline.

The source list the tool reads is the converter's reports.toml, one list; the tool pins
the converter package at the version tools/annual-reports declares; its PDF comes from
the host's workspace, its documents go into the Thread's corpus as a proposal; the
participant checks the findings, and the map of the report is its own Workflow.
"""

from __future__ import annotations

import tomllib
from typing import Final

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.tools import ToolContent, ToolRuntime
from dmw.content.process.value_kinds import ValueKind
from tests.seed.annual_reports_files import SEED_DIRECTORY, STARTER_DIRECTORY

CONVERTER_DIRECTORY: Final = SEED_DIRECTORY.parents[2] / "tools" / "annual-reports"
TOOL_FILE: Final = STARTER_DIRECTORY / "tools" / "convert_annual_report.py"


def _definition(relative: str) -> object:
    return parse_definition((STARTER_DIRECTORY / relative).read_bytes()).content


def test_the_source_list_artifact_is_the_converters_reports_toml() -> None:
    artifact = _definition("artifacts/annual-report-sources.json")

    assert isinstance(artifact, ArtifactContent)
    assert artifact.schema_name == "dmw-annual-reports/1"
    reports = tomllib.loads((CONVERTER_DIRECTORY / "reports.toml").read_text(encoding="utf-8"))
    assert artifact.content == reports


def test_the_converter_tool_pins_the_converter_version_tools_annual_reports_declares() -> None:
    tool = parse_definition(TOOL_FILE.read_bytes()).content
    project = tomllib.loads((CONVERTER_DIRECTORY / "pyproject.toml").read_text(encoding="utf-8"))

    assert isinstance(tool, ToolContent)
    assert tool.runtime is ToolRuntime.PYTHON
    environment = tool.python_environment()
    assert environment is not None
    assert f"dmw-annual-reports=={project['project']['version']}" in environment.dependencies
    assert project["project"]["dependencies"][0] in environment.dependencies
    assert tool.interface().outputs == {
        "corpus": ValueKind.CORPUS_IMPORT,
        "findings": ValueKind.TEXT,
    }
