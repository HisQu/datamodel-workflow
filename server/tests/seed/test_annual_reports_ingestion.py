"""The annual-reports seed's "Ingest a report" Workflow: a report goes into the corpus
through a reviewed Python tool and a curator, as items describe it, offline.

The source list the tool reads is the converter's reports.toml, one list; the tool pins
the converter package at the version tools/annual-reports declares; its PDF comes from
the host's workspace, its documents go into the Thread's corpus as a proposal; the
participant checks the findings, and the map of the report is its own Workflow.
"""

from __future__ import annotations

import importlib.util
import sys
import tomllib
from typing import TYPE_CHECKING, Final

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.step_responses import WorkspaceFileResponse
from dmw.content.process.steps import HumanStepDefinition, StepContent
from dmw.content.process.tool_steps import CorpusProposalTarget, ToolStepDefinition
from dmw.content.process.tools import ToolContent, ToolRuntime
from dmw.content.process.value_kinds import ValueKind
from tests.seed.annual_reports_files import SEED_DIRECTORY, STARTER_DIRECTORY

if TYPE_CHECKING:
    from types import ModuleType

CONVERTER_DIRECTORY: Final = SEED_DIRECTORY.parents[2] / "tools" / "annual-reports"
TOOL_FILE: Final = STARTER_DIRECTORY / "tools" / "convert_annual_report.py"


def _repin() -> ModuleType:
    specification = importlib.util.spec_from_file_location(
        "annual_reports_repin", SEED_DIRECTORY / "repin.py"
    )
    assert specification is not None
    assert specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    sys.modules[specification.name] = module
    specification.loader.exec_module(module)
    return module


def _definition(relative: str) -> object:
    return parse_definition((STARTER_DIRECTORY / relative).read_bytes()).content


def test_the_source_list_artifact_is_the_converters_reports_toml() -> None:
    repin = _repin()
    artifact = _definition("artifacts/annual-report-sources.json")

    assert repin.source_list_problems(write=False) == []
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


def test_the_workflow_takes_a_workspace_pdf_and_proposes_into_the_bound_corpus() -> None:
    choose = _definition("steps/choose-report.json")
    convert = _definition("steps/convert-report.json")
    check = _definition("steps/check-findings.json")

    assert isinstance(choose, StepContent)
    assert isinstance(choose.definition, HumanStepDefinition)
    assert isinstance(choose.definition.response, WorkspaceFileResponse)
    assert choose.definition.response.suffixes == (".pdf",)
    assert isinstance(convert, StepContent)
    assert isinstance(convert.definition, ToolStepDefinition)
    assert convert.definition.propose is not None
    target = convert.definition.propose.target
    assert isinstance(target, CorpusProposalTarget)
    assert target.corpus == "bound"
    assert isinstance(check, StepContent)
    assert isinstance(check.definition, HumanStepDefinition)
    assert set(check.definition.inputs) == {"findings", "import"}


def test_bayer_note_34_is_left_out_by_the_reviewed_source_list() -> None:
    artifact = _definition("artifacts/annual-report-sources.json")

    assert isinstance(artifact, ArtifactContent)
    assert isinstance(artifact.content, dict)
    defaults = artifact.content["defaults"]
    assert isinstance(defaults, dict)
    exclusions = defaults["exclude_sections"]
    assert isinstance(exclusions, list)
    assert "(?i)bezüge des vorstands" in exclusions
