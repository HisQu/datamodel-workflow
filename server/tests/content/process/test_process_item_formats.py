"""The file formats of tools, skills and artifacts, `dmw-step/1` and `dmw-workflow/1` read as
`/2`, value kinds, capability requirements and skill rendering (processes.md P-1, P-2,
P-7, P-8; capabilities.md CAP-5). Pure; fictional content only."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.content.process.artifacts import ArtifactContent, parse_artifact, serialise_artifact
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.requirements import (
    AtLeastRequirement,
    EqualsRequirement,
    requirement_problems,
)
from dmw.content.process.skill_rendering import (
    ALLOWED_FRONTMATTER_KEYS,
    BundledToolSummary,
    render_skill,
)
from dmw.content.process.skills import SkillContent, parse_skill, serialise_skill
from dmw.content.process.steps import AgentStepDefinition, AnnotationsOutput, StepContent
from dmw.content.process.tools import (
    ModelLocation,
    ModelUse,
    ToolContent,
    parse_tool,
    serialise_tool,
)
from dmw.content.process.value_kinds import ValueKind, value_problems
from dmw.content.process.workflows import StepUse, WorkflowContent, WorkflowRole
from dmw.kernel.config import shipped_capability_vocabulary
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue

ITEM: Final = ItemId.parse("0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a")
BLOB: Final = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad"
REFERENCE: Final = f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@{BLOB}"
CONTENT_VERSION: Final = f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9c@{BLOB}"
SHA_ZERO: Final = "sha256:" + "0" * 64

TOOL_FILE: Final = """// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a"
// name = "expand_abbreviations"
// description = "Expand known abbreviations in text units."
// runtime = "node"
// model_use = "none"
//
// [inputs.units]
// accepts = ["text_units"]
// required = true
//
// [parameters.case_sensitive]
// type = "boolean"
// default = false
//
// [outputs.expanded]
// kind = "text_units"
//
// [limits]
// timeout_seconds = 120
// memory_megabytes = 256
// output_megabytes = 64
// ///
import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";
"""


FICTIONAL_MODEL_TABLE: Final = """// [model]
// location = "local"
// id = "example-org/fictional-embedder"
// revision = "0123456789abcdef0123456789abcdef01234567"
// dimension = 8
//
"""


def embedding_tool_file(location: str = "local") -> str:
    """`TOOL_FILE` as an embedding tool with a fictional model (vector-search.md V-4)."""
    return TOOL_FILE.replace('model_use = "none"', 'model_use = "embedding"').replace(
        "// [limits]", FICTIONAL_MODEL_TABLE.replace('"local"', f'"{location}"') + "// [limits]"
    )


def _tool_file(key: str, value: str) -> bytes:
    pattern = rf"^// {key} = .*$"
    return re.sub(pattern, f"// {key} = {value}", TOOL_FILE, flags=re.MULTILINE).encode()


def _stored_problems(work: Callable[[], object]) -> str:
    with pytest.raises(DmwError) as raised:
        work()
    assert raised.value.code is ErrorCode.STORED_CONTENT_INVALID
    return compact_json_text(dict(raised.value.details))


# ------------------------------------------------------------------ tools


def test_a_tool_file_parses_and_writes_back_in_canonical_form() -> None:
    stored = parse_tool(TOOL_FILE.encode())

    assert stored.item_id == ITEM
    assert stored.content.name == "expand_abbreviations"
    assert stored.content.inputs["units"].accepts == (ValueKind.TEXT_UNITS,)
    assert stored.content.code.startswith("import { readRequest")
    canonical = serialise_tool(ITEM, stored.content)
    assert parse_tool(canonical).content == stored.content
    assert serialise_tool(ITEM, parse_tool(canonical).content) == canonical


def test_an_embedding_tool_names_its_model_and_round_trips() -> None:
    tool = parse_tool(embedding_tool_file().encode()).content

    assert tool.model_use is ModelUse.EMBEDDING
    assert tool.model is not None
    assert (tool.model.location, tool.model.id, tool.model.dimension) == (
        ModelLocation.LOCAL,
        "example-org/fictional-embedder",
        8,
    )
    assert tool.interface().model == tool.model
    canonical = serialise_tool(ITEM, tool)
    assert b"// [model]" in canonical
    assert parse_tool(canonical).content == tool


def test_a_tool_without_inputs_or_parameters_round_trips() -> None:
    tool = parse_tool(TOOL_FILE.encode()).content.model_copy(
        update={"inputs": {}, "parameters": {}}
    )

    assert parse_tool(serialise_tool(ITEM, tool)).content == tool


@pytest.mark.parametrize(
    ("tool_file", "expected"),
    [
        (_tool_file("format", '"dmw-tool/2"'), "format is not"),
        (_tool_file("item_id", '"not-an-id"'), "item_id"),
        (_tool_file("model_use", '"completion"'), "reserved"),
        (_tool_file("runtime", '"python"'), "runtime"),
        (_tool_file("name", '"Expand"'), "name"),
        (TOOL_FILE.split("// ///\nimport")[0].encode(), "closing"),
        (TOOL_FILE.replace('// runtime = "node"', 'runtime = "node"').encode(), "comment"),
        (
            # A recorded result is named by reference, never made by a tool (G-C1 lets a
            # tool make a change set: a staged revision of one it was given).
            TOOL_FILE.replace('kind = "text_units"', 'kind = "result"').encode(),
            "cannot produce",
        ),
        (TOOL_FILE.replace("default = false", 'default = "no"').encode(), "default"),
        (TOOL_FILE.replace("// [limits]", "// [limits").encode(), "TOML"),
        (_tool_file("model_use", '"embedding"'), "[model]"),
        (
            embedding_tool_file().replace('model_use = "embedding"', 'model_use = "none"').encode(),
            "[model]",
        ),
        (
            embedding_tool_file().replace('revision = "0123', 'revision = "main').encode(),
            "revision",
        ),
    ],
)
def test_a_tool_file_that_breaks_a_rule_is_refused_with_the_rule(
    tool_file: bytes, expected: str
) -> None:
    assert expected in _stored_problems(lambda: parse_tool(tool_file))


def test_tool_content_of_the_api_needs_at_least_one_output() -> None:
    fields = parse_tool(TOOL_FILE.encode()).content.model_dump(mode="json")
    fields["outputs"] = {}

    with pytest.raises(ValidationError):
        ToolContent.model_validate(fields)


# ------------------------------------------------------------------ skills

SKILL_FILE: Final = f"""<!-- dmw-skill/1 -->
<!-- item_id: {ITEM} -->
<!-- name: ontology-lookup -->
<!-- description: Find the ontology terms a text needs by looking them up step by step. -->
<!-- file: references/conventions.md = artifact 0192f0e2-7b1e-7c4d-9b1a-3f5e6d7c8b9a -->
<!-- file: scripts/expand.mjs = tool {REFERENCE} -->

# Ontology lookup

Search, then read cards.
"""


def test_a_skill_file_parses_and_writes_back_byte_for_byte() -> None:
    stored = parse_skill(SKILL_FILE.encode())

    assert stored.content.name == "ontology-lookup"
    assert len(stored.content.files) == 2
    assert serialise_skill(stored.item_id, stored.content) == SKILL_FILE.encode()


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("name: ontology-lookup", "name: Ontology-Lookup"),
        ("name: ontology-lookup", "name: ontology--lookup"),
        ("name: ontology-lookup", "name: -ontology-lookup"),
        ("name: ontology-lookup", f"name: {'a' * 65}"),
        ("file: references/conventions.md", "file: references/../secrets.md"),
        ("file: references/conventions.md", "file: notes/conventions.md"),
        ("scripts/expand.mjs = tool", "references/conventions.md = tool"),
        (f"tool {REFERENCE}", "tool 0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a"),
        ("<!-- name: ontology-lookup -->\n", ""),
    ],
)
def test_a_skill_that_breaks_the_agent_skills_rules_is_refused(old: str, new: str) -> None:
    assert old in SKILL_FILE
    _stored_problems(lambda: parse_skill(SKILL_FILE.replace(old, new, 1).encode()))


# ------------------------------------------------------------------ artifacts


def _artifact(**changes: JsonValue) -> ArtifactContent:
    fields: dict[str, JsonValue] = {
        "kind": "artifact",
        "name": "Fictional annotation guideline",
        "media_type": "text/markdown",
        "schema": "markdown",
        "derived_from": [CONTENT_VERSION, REFERENCE],
        "content": "# Guideline\n\nMark persons.\n",
        **changes,
    }
    return ArtifactContent.model_validate(fields)


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {
            "media_type": "application/json",
            "schema": "dmw-abbreviation-table/1",
            "content": {"entries": [{"abbreviation": "Kl.", "expansion": "Kloster"}]},
        },
    ],
    ids=["markdown", "json"],
)
def test_an_artifact_round_trips_with_what_it_was_derived_from(
    changes: dict[str, JsonValue],
) -> None:
    artifact = _artifact(**changes)
    stored = parse_artifact(serialise_artifact(ITEM, artifact))

    assert stored.item_id == ITEM
    assert stored.content == artifact
    assert stored.content.derived_from == (CONTENT_VERSION, REFERENCE)
    assert parse_definition(serialise_artifact(ITEM, artifact)).content == artifact


@pytest.mark.parametrize(
    "changes",
    [
        {"content": {"not": "markdown"}},
        {"derived_from": ["not a reference"]},
        {"derived_from": [REFERENCE, REFERENCE]},
        {"schema": "Not A Schema"},
    ],
)
def test_an_artifact_that_breaks_a_rule_is_refused(changes: dict[str, JsonValue]) -> None:
    with pytest.raises(ValidationError):
        _artifact(**changes)


# ------------------------------------------------------------------ /1 read as /2


def _step_version_1(**changes: JsonValue) -> dict[str, JsonValue]:
    return {
        "format": "dmw-step/1",
        "item_id": str(ITEM),
        "kind": "agent",
        "name": "Annotate",
        "description": "",
        "prompt": REFERENCE,
        "placeholders": {},
        "inputs": {},
        "tools": {"dmw": ["read_source_text"], "skill_servers": [], "agent_skills": ["local"]},
        "output": {"kind": "text"},
        "session": {"mode": "isolated"},
        "context_compaction": {"method": "none", "version": 1, "parameters": {}},
        "required_capabilities": {
            "text": True,
            "reasoning": False,
            "tools": True,
            "skills": False,
            "image_input": False,
            "minimum_context_tokens": 32000,
        },
        "limits": {"timeout_seconds": 600, "maximum_tool_rounds": 20},
        **changes,
    }


def test_a_version_1_step_is_read_as_version_2_with_the_same_capabilities() -> None:
    content = parse_definition(compact_json_text(_step_version_1()).encode()).content

    assert isinstance(content, StepContent)
    step = content.definition
    assert isinstance(step, AgentStepDefinition)
    assert step.skills == ()
    assert step.tools.item_tools == ()
    assert step.requirements == (
        EqualsRequirement(capability="text", equals=True),
        EqualsRequirement(capability="tools", equals=True),
        AtLeastRequirement(capability="context_tokens", at_least=32000),
    )
    assert step.limits is not None
    assert step.limits.maximum_tool_runs == 0


def test_a_version_1_annotation_step_keeps_its_destination_knowledge_data() -> None:
    fields = _step_version_1(
        placeholders={
            "labels": {
                "source": "selector",
                "selector": {
                    "kind": "label_list",
                    "version": 1,
                    "label_list": {"item": str(ITEM)},
                    "include_guidelines": False,
                    "include_examples": "none",
                },
            }
        },
        output={"kind": "annotations", "label_list_placeholder": "labels", "required": True},
    )
    content = parse_definition(compact_json_text(fields).encode()).content

    assert isinstance(content, StepContent)
    assert isinstance(content.definition, AgentStepDefinition)
    assert isinstance(content.definition.output, AnnotationsOutput)
    assert content.definition.output.destination.value == "knowledge_data"


def test_a_version_1_workflow_is_read_as_version_2_with_every_step_main() -> None:
    fields = {
        "format": "dmw-workflow/1",
        "item_id": str(ITEM),
        "name": "One step",
        "description": "",
        "structure": {"kind": "sequence"},
        "steps": [
            {"key": "annotate", "step": REFERENCE, "start": "automatic", "input_bindings": {}}
        ],
        "derived_from": None,
    }
    content = parse_definition(compact_json_text(fields).encode()).content

    assert isinstance(content, WorkflowContent)
    assert content.exports == {}
    step = content.steps[0]
    assert isinstance(step, StepUse)
    assert step.role is WorkflowRole.MAIN


# ------------------------------------------------------------------ values, requirements


@pytest.mark.parametrize(
    ("kind", "value", "valid"),
    [
        (
            ValueKind.TEXT_UNITS,
            [{"unit": "u", "text": "x", "text_sha256": SHA_ZERO, "source_map": []}],
            True,
        ),
        (ValueKind.TEXT_UNITS, [{"unit": "u", "text": "x"}], False),
        (ValueKind.ITEM, {"kind": "artifact", "content": {}}, True),
        (ValueKind.ITEM, {"kind": "no_such_kind", "content": {}}, False),
        (ValueKind.ITEM_REFS, [{"ref": REFERENCE, "score": 0.5}], True),
        (
            ValueKind.ITEM_REFS,
            [
                {
                    "ref": f"{REFERENCE}#subentry.2",
                    "score": 0.91,
                    "refers_to": "segment",
                    "label": "Entry 12, sub-entry 2",
                    "snippet": "Gerold Erdacht, a fictional cleric",
                }
            ],
            True,
        ),
        (ValueKind.ITEM_REFS, [{"ref": REFERENCE, "score": float("nan")}], False),
        (ValueKind.ITEM_REFS, [{"ref": REFERENCE, "score": 1, "refers_to": "planet"}], False),
        (ValueKind.ITEM_REFS, [{"ref": REFERENCE, "score": 1, "snippet": ""}], False),
        (ValueKind.CHECK_REPORT, {"results": []}, False),
        (ValueKind.CHANGE_SET, {"change_set_id": "x"}, False),
    ],
)
def test_a_value_is_checked_against_its_kind(
    kind: ValueKind, value: JsonValue, *, valid: bool
) -> None:
    assert (value_problems(kind, value) == ()) is valid


def test_requirements_name_vocabulary_keys_once_with_values_of_their_type() -> None:
    vocabulary = shipped_capability_vocabulary()
    requirements = (
        EqualsRequirement(capability="tools", equals=True),
        AtLeastRequirement(capability="context_tokens", at_least=8000),
    )

    assert requirement_problems(requirements, vocabulary) == ()
    assert requirement_problems(
        (EqualsRequirement(capability="telepathy", equals=True),), vocabulary
    )
    assert requirement_problems((AtLeastRequirement(capability="tools", at_least=1),), vocabulary)
    assert requirement_problems((EqualsRequirement(capability="tools", equals=3),), vocabulary)
    assert requirement_problems(requirements + requirements, vocabulary)
    # A key added to the vocabulary is usable at once, with no code change (CAP-5).
    assert (
        requirement_problems((EqualsRequirement(capability="pdf_input", equals=True),), vocabulary)
        == ()
    )


# ------------------------------------------------------------------ skill rendering


def _frontmatter(skill_md: str) -> dict[str, str]:
    """The Agent Skills reference validator's reading: `---`, YAML, `---` at the start."""
    assert skill_md.startswith("---\n")
    block = skill_md[4 : skill_md.index("\n---\n", 4)]
    keys: dict[str, str] = {}
    for line in block.splitlines():
        if not line.startswith(" "):
            key, _, value = line.partition(":")
            keys[key] = value.strip()
    return keys


def _bundled_tool(reference: VersionRef) -> BundledToolSummary:
    return BundledToolSummary(
        path="scripts/expand.mjs",
        reference=reference,
        name="expand_abbreviations",
        description="Expand known abbreviations.",
    )


def test_a_rendered_skill_passes_the_agent_skills_rules_and_names_its_tools() -> None:
    skill = SkillContent.model_validate(
        {
            "kind": "skill",
            "name": "ontology-lookup",
            "description": 'Find terms: step by step, "carefully".',
            "files": [],
            "body": "# Ontology lookup\n",
        }
    )
    reference = VersionRef.parse(REFERENCE)
    artifacts = {"references/conventions.md": "Use English labels.\n"}
    rendered = render_skill(reference, skill, artifacts, (_bundled_tool(reference),))
    skill_md = rendered.files["SKILL.md"].decode()
    frontmatter = _frontmatter(skill_md)

    assert set(frontmatter) <= ALLOWED_FRONTMATTER_KEYS
    assert frontmatter["name"] == rendered.name == "ontology-lookup"
    assert json.loads(frontmatter["description"]) == skill.description
    assert "run_tool" in skill_md
    assert "expand_abbreviations" in skill_md
    assert rendered.files["references/conventions.md"] == b"Use English labels.\n"
    assert "scripts/expand.mjs" not in rendered.files
    again = render_skill(reference, skill, artifacts, (_bundled_tool(reference),))
    assert again.digest == rendered.digest
