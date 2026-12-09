"""The bump DMW proposes for one item, and ADR-0028's class, from the same reasons
(ADR-0033 D3, built provisionally; ADR-0028-D2). Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.content.public.process import Label, SkillContent, StepContent, WorkflowContent
from dmw.content.public.project import (
    CheckedGraph,
    DerivationRuleContent,
    OntologyModuleContent,
    ProjectItemKind,
    ShapesContent,
)
from dmw.content.versions.item_changes import change_class, version_bump
from dmw.content.versions.reasons import ChangeReason
from dmw.content.versions.semantic_versions import VersionBump
from dmw.kernel.config import ChangeKind
from dmw.kernel.ids import ItemId
from tests.content.fictional_definitions import ANNOTATION_PROMPT, LABELS, annotation_step, workflow
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from dmw.content.project.item_contents import AnyItemContent

CODEC: Final = item_file_codec()
ITEM: Final = ItemId.generate()
PROMPT_PIN: Final = f"{ItemId.generate()}@{'a' * 40}"
OTHER_PROMPT_PIN: Final = f"{PROMPT_PIN.split('@')[0]}@{'b' * 40}"
STEP_PINS: Final[tuple[str, str, str]] = (
    f"{ItemId.generate()}@{'c' * 40}",
    f"{ItemId.generate()}@{'c' * 40}",
    f"{ItemId.generate()}@{'c' * 40}",
)


def _bytes(content: AnyItemContent) -> bytes:
    return CODEC.serialise(ITEM, content)


def _bump(
    kind: ProjectItemKind, before: AnyItemContent, after: AnyItemContent
) -> tuple[VersionBump, frozenset[ChangeReason]]:
    proposal = version_bump(kind, _bytes(before), _bytes(after), rdf=CODEC.rdf)
    return proposal.bump, frozenset(proposal.reasons)


def _class(kind: ProjectItemKind, before: AnyItemContent, after: AnyItemContent) -> ChangeKind:
    return change_class(kind, _bytes(before), _bytes(after), rdf=CODEC.rdf)


def test_renaming_a_prompt_is_an_editorial_patch() -> None:
    renamed = ANNOTATION_PROMPT.model_copy(update={"name": "Annotate people and places"})
    assert _bump(ProjectItemKind.PROMPT, ANNOTATION_PROMPT, renamed) == (
        VersionBump.PATCH,
        frozenset({ChangeReason.EDITORIAL}),
    )
    assert _class(ProjectItemKind.PROMPT, ANNOTATION_PROMPT, renamed) is ChangeKind.EDITORIAL


def test_rewording_a_prompt_is_minor_and_may_change_the_method() -> None:
    reworded = ANNOTATION_PROMPT.model_copy(
        update={"text": ANNOTATION_PROMPT.text.replace("You annotate", "Please annotate")}
    )
    proposal = version_bump(
        ProjectItemKind.PROMPT, _bytes(ANNOTATION_PROMPT), _bytes(reworded), rdf=CODEC.rdf
    )
    assert proposal.bump is VersionBump.MINOR
    assert proposal.may_change_method
    assert _class(ProjectItemKind.PROMPT, ANNOTATION_PROMPT, reworded) is ChangeKind.PROCESS


def test_a_new_placeholder_changes_the_prompts_signature() -> None:
    extended = ANNOTATION_PROMPT.model_copy(
        update={"text": ANNOTATION_PROMPT.text + "\nNotes:\n{notes}\n"}
    )
    assert _bump(ProjectItemKind.PROMPT, ANNOTATION_PROMPT, extended) == (
        VersionBump.MAJOR,
        frozenset({ChangeReason.PLACEHOLDERS_CHANGED}),
    )


def _step(**inputs: dict[str, object]) -> StepContent:
    step = annotation_step(PROMPT_PIN, str(ItemId.generate()))
    fields = step.model_dump(mode="json")
    fields["definition"]["inputs"] = inputs
    return StepContent.model_validate(fields)


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        (
            {},
            {"notes": {"accepts": ["text"], "required": False}},
            (VersionBump.MINOR, ChangeReason.INPUTS_ADDED),
        ),
        (
            {},
            {"notes": {"accepts": ["text"], "required": True}},
            (VersionBump.MAJOR, ChangeReason.REQUIRED_INPUTS_ADDED),
        ),
        (
            {"notes": {"accepts": ["text"], "required": False}},
            {"notes": {"accepts": ["text"], "required": True}},
            (VersionBump.MAJOR, ChangeReason.INPUTS_BECAME_REQUIRED),
        ),
    ],
    ids=["an optional input added", "a required input added", "an optional input required"],
)
def test_a_steps_inputs_decide_its_bump(
    before: dict[str, dict[str, object]],
    after: dict[str, dict[str, object]],
    expected: tuple[VersionBump, ChangeReason],
) -> None:
    bump, reasons = _bump(ProjectItemKind.STEP, _step(**before), _step(**after))
    assert (bump, expected[1] in reasons) == (expected[0], True)


def test_a_step_pinning_its_reworded_prompt_is_minor() -> None:
    before = annotation_step(PROMPT_PIN, "0192f0a0-0000-7000-8000-000000000001")
    after = annotation_step(OTHER_PROMPT_PIN, "0192f0a0-0000-7000-8000-000000000001")
    assert _bump(ProjectItemKind.STEP, before, after) == (
        VersionBump.MINOR,
        frozenset({ChangeReason.STEP_PROMPT_CHANGED}),
    )


def _workflow(steps: tuple[str, str, str]) -> WorkflowContent:
    return workflow(*steps)


def test_a_workflows_steps_decide_its_bump() -> None:
    base = _workflow(STEP_PINS)
    repinned = _workflow((STEP_PINS[0], f"{STEP_PINS[1].split('@')[0]}@{'d' * 40}", STEP_PINS[2]))
    assert _bump(ProjectItemKind.WORKFLOW, base, repinned)[0] is VersionBump.MINOR

    fewer = base.model_copy(update={"steps": base.steps[:2], "exports": {}})
    bump, reasons = _bump(ProjectItemKind.WORKFLOW, base.model_copy(update={"exports": {}}), fewer)
    assert bump is VersionBump.MAJOR
    assert ChangeReason.STEPS_REMOVED in reasons


def _module(turtle: str) -> OntologyModuleContent:
    return OntologyModuleContent(
        kind="ontology_module", name="Fictional core", turtle=PREFIXES + turtle
    )


BASE_MODEL: Final = 'ex:Person a owl:Class ; rdfs:label "Person"@en .\n'
HEADER: Final = '<https://example.org/fictional-ontology> a owl:Ontology ; owl:versionInfo "{}" .\n'


@pytest.mark.parametrize(
    ("after", "bump", "change_kind"),
    [
        (
            'ex:Person a owl:Class ; rdfs:label "Human"@en .\n',
            VersionBump.PATCH,
            ChangeKind.EDITORIAL,
        ),
        (
            BASE_MODEL + 'ex:Place a owl:Class ; rdfs:label "Place"@en .\n',
            VersionBump.MINOR,
            ChangeKind.DATA_MODEL,
        ),
        (
            BASE_MODEL
            + 'ex:Monk a owl:Class ; rdfs:label "Monk"@en ; rdfs:subClassOf ex:Person .\n',
            VersionBump.MINOR,
            ChangeKind.DATA_MODEL,
        ),
        (
            'ex:Place a owl:Class ; rdfs:label "Place"@en .\n',
            VersionBump.MAJOR,
            ChangeKind.DATA_MODEL,
        ),
        (  # The header's new version is no term, but no annotation either (ADR-0028-D2).
            'ex:Person a owl:Class ; rdfs:label "Human"@en .\n' + HEADER.format("2"),
            VersionBump.MINOR,
            ChangeKind.DATA_MODEL,
        ),
    ],
)
def test_term_changes_decide_an_ontology_modules_bump(
    after: str, bump: VersionBump, change_kind: ChangeKind
) -> None:
    before = _module(BASE_MODEL + (HEADER.format("1") if "Ontology" in after else ""))
    assert _bump(ProjectItemKind.ONTOLOGY_MODULE, before, _module(after))[0] is bump
    assert _class(ProjectItemKind.ONTOLOGY_MODULE, before, _module(after)) is change_kind


@pytest.mark.parametrize(
    ("after", "reasons"),
    [
        (BASE_MODEL, {ChangeReason.GRAPH_CHANGED}),
        ('ex:Person a owl:Class ; rdfs:label "Human"@en .\n', {ChangeReason.GRAPH_CHANGED}),
        (
            BASE_MODEL + 'ex:Place a owl:Class ; rdfs:label "Place"@en .\n',
            {ChangeReason.GRAPH_CHANGED, ChangeReason.TERMS_ADDED},
        ),
    ],
    ids=["alone", "with_a_label", "with_a_term"],
)
def test_moving_an_ontology_module_to_another_graph_is_a_major_model_change(
    after: str, reasons: set[ChangeReason]
) -> None:
    """The `graph` header says which model the module extends (ADR-0029 V-c)."""
    before = _module(BASE_MODEL)
    moved = _module(after).model_copy(update={"graph": CheckedGraph.PROCESS})
    bump, found = _bump(ProjectItemKind.ONTOLOGY_MODULE, before, moved)
    assert (bump, found) == (VersionBump.MAJOR, frozenset(reasons))
    assert _class(ProjectItemKind.ONTOLOGY_MODULE, before, moved) is ChangeKind.DATA_MODEL


def test_relinking_a_label_to_another_term_is_major_and_a_data_model_change() -> None:
    person, place = LABELS.labels
    relinked = Label.model_validate(
        person.model_dump() | {"ontology_terms": ("http://example.invalid/fictional#Human",)}
    )
    after = LABELS.model_copy(update={"labels": (relinked, place)})
    assert _bump(ProjectItemKind.LABEL_LIST, LABELS, after)[0] is VersionBump.MAJOR
    assert _class(ProjectItemKind.LABEL_LIST, LABELS, after) is ChangeKind.DATA_MODEL


def _shapes(turtle: str, **headers: object) -> ShapesContent:
    return ShapesContent.model_validate(
        {
            "kind": "shapes",
            "name": "Fictional person shapes",
            "turtle": PREFIXES + "@prefix dash: <http://datashapes.org/dash#> .\n" + turtle,
            **headers,
        }
    )


BASE_SHAPES: Final = (
    "ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:PersonName .\n"
    "ex:PersonName sh:path rdfs:label ; sh:minCount 1 .\n"
)


ANONYMOUS_SHAPES: Final = (
    "ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;\n"
    '    sh:property [ sh:path rdfs:label ; sh:minCount 1 ; sh:name "Name"@en ] .\n'
)


@pytest.mark.parametrize(
    ("before", "after", "change_kind"),
    [
        (
            BASE_SHAPES,
            BASE_SHAPES
            + 'ex:PersonName sh:name "Name"@en ; sh:description "As written"@en ; sh:order 1 ;\n'
            "    sh:group ex:Identity ; dash:viewer dash:LiteralViewer ;\n"
            "    dash:editor dash:TextFieldEditor .\n"
            'ex:Identity a sh:PropertyGroup ; rdfs:label "Identity"@en ; sh:order 0 .\n',
            ChangeKind.EDITORIAL,
        ),
        (BASE_SHAPES, BASE_SHAPES + "ex:PersonName sh:maxCount 1 .\n", ChangeKind.DATA_MODEL),
        (
            BASE_SHAPES,
            BASE_SHAPES + "ex:PersonName a sh:PropertyGroup ; sh:maxCount 1 .\n",
            ChangeKind.DATA_MODEL,
        ),
        (
            ANONYMOUS_SHAPES,
            ANONYMOUS_SHAPES.replace('sh:name "Name"@en', 'sh:name "Full name"@en'),
            ChangeKind.EDITORIAL,
        ),
        (
            ANONYMOUS_SHAPES,
            ANONYMOUS_SHAPES.replace("sh:minCount 1", "sh:minCount 2"),
            ChangeKind.DATA_MODEL,
        ),
    ],
    ids=[
        "display hints",
        "a count",
        "a group that counts",
        "an anonymous shape's name",
        "an anonymous shape's count",
    ],
)
def test_only_display_hints_make_a_shapes_change_editorial(
    before: str, after: str, change_kind: ChangeKind
) -> None:
    assert _class(ProjectItemKind.SHAPES, _shapes(before), _shapes(after)) is change_kind


@pytest.mark.parametrize(
    "headers",
    [
        {"inference": "owl_2_rl"},
        {"graph": "process"},
        {"recorded_shapes": (f"{FICTIONAL_NAMESPACE}PersonShape",)},
    ],
    ids=["inference", "graph", "recorded_shapes"],
)
@pytest.mark.parametrize("added", ["", "ex:PersonName sh:order 1 .\n"], ids=["alone", "with_hint"])
def test_what_shapes_check_is_never_editorial(headers: dict[str, object], added: str) -> None:
    after = _shapes(BASE_SHAPES + added, **headers)
    assert _class(ProjectItemKind.SHAPES, _shapes(BASE_SHAPES), after) is ChangeKind.DATA_MODEL
    assert _bump(ProjectItemKind.SHAPES, _shapes(BASE_SHAPES), after)[0] is VersionBump.MAJOR


RULE: Final = DerivationRuleContent(
    kind="derivation_rule",
    name="Fictional residence",
    sparql=f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\n"
    "CONSTRUCT { ?person ex:resident true } WHERE { ?person ex:livesIn ?place }",
)


def test_a_derivation_rule_is_part_of_the_data_model() -> None:
    # Spec: ADR-0048 (built provisionally): a rule decides what the data model derives, so
    # adding or rewriting one is a data-model change; renaming it alone is editorial.
    kind = ProjectItemKind.DERIVATION_RULE
    rewritten = RULE.model_copy(update={"sparql": RULE.sparql.replace("true", "false")})
    renamed = RULE.model_copy(update={"name": "Fictional residents"})
    assert change_class(kind, None, _bytes(RULE), rdf=CODEC.rdf) is ChangeKind.DATA_MODEL
    assert _class(kind, RULE, rewritten) is ChangeKind.DATA_MODEL
    assert ChangeReason.CONTENT_CHANGED in _bump(kind, RULE, rewritten)[1]
    assert _class(kind, RULE, renamed) is ChangeKind.EDITORIAL


def test_an_added_or_removed_item_is_never_editorial() -> None:
    assert change_class(ProjectItemKind.PROMPT, None, _bytes(ANNOTATION_PROMPT), rdf=CODEC.rdf) is (
        ChangeKind.PROCESS
    )


def test_rewording_a_tool_part_counts_as_rewording_the_tool_not_as_a_new_interface() -> None:
    # Spec: package B (orchestrator, 19 Nov): a tool part's label and description are the
    # words a person reads, judged as the tool's own description is; the interface a step
    # relies on is the rest of the part.
    tool = parse_tool(TOOL_FILE.encode()).content
    units = tool.inputs["units"]

    def with_units(**changes: object) -> AnyItemContent:
        return tool.model_copy(update={"inputs": {"units": units.model_copy(update=changes)}})

    reworded = with_units(label="Text units", description="The passages to expand.")
    described = tool.model_copy(update={"description": "Expand abbreviations in passages."})
    assert _bump(ProjectItemKind.TOOL, tool, reworded) == _bump(
        ProjectItemKind.TOOL, tool, described
    )
    assert (
        ChangeReason.TOOL_INTERFACE_CHANGED
        in _bump(ProjectItemKind.TOOL, tool, with_units(required=not units.required))[1]
    )


def _skill(*paths: str) -> SkillContent:
    files = [{"path": path, "tool": f"{ItemId.generate()}@{'d' * 40}"} for path in paths]
    return SkillContent.model_validate(
        {
            "kind": "skill",
            "name": "fictional-tools",
            "description": "Fictional tools.",
            "files": files,
            "body": "Use them.",
        }
    )


def test_a_skill_that_loses_its_script_is_still_an_executable_change() -> None:
    """ADR-0028-D2: the kind's class is read from both sides of the diff, so removing a
    script file is reviewed as the executable change it is."""
    before, after = _skill("scripts/expand.mjs"), _skill()
    assert _class(ProjectItemKind.SKILL, before, after) is ChangeKind.EXECUTABLE
    assert _class(ProjectItemKind.SKILL, after, before) is ChangeKind.EXECUTABLE


def test_markdown_bundles_in_any_spelling_leave_a_skill_routine() -> None:
    """Only non-Markdown files make a skill executable (reviews.md R-2)."""
    before = _skill("references/GLOSSARY.MD", "references/notes.markdown")
    after = before.model_copy(update={"body": "Use them carefully."})
    assert _class(ProjectItemKind.SKILL, before, after) is ChangeKind.PROCESS
