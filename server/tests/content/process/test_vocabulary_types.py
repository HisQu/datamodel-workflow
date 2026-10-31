"""Workflows and steps typed with project terms, and Workflow ancestry (processes.md P-18,
P-16): files without the fields keep their bytes, a type must extend the item's DMW class
in the project's model, and a Workflow source must be another Workflow's exact version.
Pure; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.content.process.definition_files import (
    DefinitionLimits,
    parse_definition,
    serialise_definition,
)
from dmw.content.process.definition_rules import (
    UNRESOLVED_REFERENCE,
    DefinitionContext,
    ResolvedItem,
    definition_problems,
)
from dmw.content.process.graph.content_digests import content_digest
from dmw.content.process.translations import Translation, every_text, translated
from dmw.content.process.vocabulary_types import class_parents
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.ids import ItemId, ThreadId
from dmw.kernel.refs import GitObjectId, ThreadEntryRef, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.content.fictional_definitions import REVIEW_STEP

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.vocabulary_types import ClassParents

EX: Final = "https://example.invalid/fictional#"
DMWP: Final = "https://w3id.org/hisqu/dmw/process#"
MODEL: Final = f"""@prefix ex: <{EX}> .
@prefix dmwp: <{DMWP}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:ModellingWorkflow a owl:Class ; rdfs:subClassOf dmwp:Workflow .
ex:ExtractionWorkflow a owl:Class ; rdfs:subClassOf ex:ModellingWorkflow .
ex:Loose a owl:Class .
ex:ExpertReview a owl:Class ; rdfs:subClassOf dmwp:HumanStepDefinition .
ex:AnyStep a owl:Class ; rdfs:subClassOf dmwp:StepDefinition .
ex:AgentOnly a owl:Class ; rdfs:subClassOf dmwp:AgentStepDefinition .
"""
LIMITS: Final = DefinitionLimits(
    maximum_item_bytes=1_000_000,
    maximum_prompt_characters=100_000,
    maximum_labels_per_list=1000,
    maximum_workflow_steps=100,
    maximum_workflow_depth=3,
    maximum_tool_file_bytes=1_000_000,
    maximum_skill_description_characters=1024,
)
STEP: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("1" * 40))
SOURCE: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("2" * 40))
PROMPT: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("3" * 40))
ENTRY: Final = ThreadEntryRef(thread_id=ThreadId.generate(), entry_number=4)


def _workflow(**changes: JsonValue) -> WorkflowContent:
    fields: dict[str, JsonValue] = {
        "kind": "workflow",
        "name": "Extract persons",
        "description": "",
        "structure": {"kind": "sequence"},
        "steps": [
            {
                "key": "review",
                "step": str(STEP),
                "role": "main",
                "start": "on_request",
                "input_bindings": {},
            }
        ],
        "exports": {},
        "derived_from": None,
        **changes,
    }
    return WorkflowContent.model_validate(fields)


def _classes() -> ClassParents:
    return class_parents(
        OxigraphRdfSyntax().parse_turtle(MODEL.encode(), maximum_triples=100).triples
    )


def _problems(content: ProcessContent, item_id: ItemId | None = None) -> dict[str, str]:
    items = {
        STEP: ResolvedItem(kind=ProjectItemKind.STEP, definition=REVIEW_STEP),
        SOURCE: ResolvedItem(kind=ProjectItemKind.WORKFLOW, definition=_workflow()),
        PROMPT: ResolvedItem(kind=ProjectItemKind.PROMPT, definition=None),
    }
    context = DefinitionContext(
        resolve=items.get,
        item_exists=lambda _kind, _item_id: False,
        catalogue=ThreadsStepCatalogue(),
        maximum_workflow_depth=3,
        model_classes=_classes,
    )
    return {
        problem.path: problem.message
        for problem in definition_problems(content, "content", context, item_id=item_id)
        if ".types." in problem.path or ".derived_from." in problem.path
    }


def test_a_file_without_the_new_fields_keeps_its_bytes_and_digest() -> None:
    item_id = ItemId.generate()
    plain = _workflow(derived_from=str(ENTRY))
    file = serialise_definition(item_id, plain, LIMITS)
    assert b'"types"' not in file
    assert b'"theme"' not in file
    assert b'"translations"' not in file
    assert f'"derived_from": "{ENTRY}"'.encode() in file, "one Thread entry stays a string"
    assert parse_definition(file).content == plain
    typed = plain.model_copy(update={"types": (f"{EX}ExtractionWorkflow",)})
    assert content_digest(typed) != content_digest(plain), "a type changes the content"


def test_a_list_of_sources_and_types_round_trips() -> None:
    item_id = ItemId.generate()
    derived = _workflow(derived_from=[str(SOURCE), str(ENTRY)], types=[f"{EX}ExtractionWorkflow"])
    assert derived.derived_from_workflows == (SOURCE,)
    assert derived.derived_from_thread_entries == (ENTRY,)
    assert parse_definition(serialise_definition(item_id, derived, LIMITS)).content == derived


@pytest.mark.parametrize(
    "changes",
    [
        {"types": []},
        {"types": [f"{EX}Loose", f"{EX}Loose"]},
        {"types": ["not an iri"]},
        {"derived_from": []},
        {"derived_from": [str(SOURCE), str(SOURCE)]},
        {"derived_from": ["neither a version nor an entry"]},
    ],
)
def test_malformed_types_and_sources_are_refused(changes: dict[str, JsonValue]) -> None:
    with pytest.raises(ValidationError):
        _workflow(**changes)


def test_a_workflow_type_must_extend_dmwp_workflow_in_the_projects_model() -> None:
    assert _problems(_workflow(types=[f"{EX}ExtractionWorkflow"])) == {}
    problems = _problems(
        _workflow(types=[f"{EX}Loose", f"{EX}Unknown", f"{DMWP}Workflow", f"{EX}AnyStep"])
    )
    assert problems == {
        "content.types.0": "The class does not extend dmwp:Workflow in the project's model.",
        "content.types.1": "No class of the project's model at this version has this IRI.",
        "content.types.2": (
            "A type is a term of the project's own namespace; DMW's classes already type "
            "every item."
        ),
        "content.types.3": "The class does not extend dmwp:Workflow in the project's model.",
    }


def test_a_workflow_theme_is_one_of_the_work_areas() -> None:
    """P-20 (F123): a theme says what a Workflow is for, one of the work areas, by which
    Workflow lists group it; it is stored as its word and read back."""
    item_id = ItemId.generate()
    themed = _workflow(theme="corpus")
    assert parse_definition(serialise_definition(item_id, themed, LIMITS)).content == themed
    with pytest.raises(ValidationError):
        _workflow(theme=f"{EX}ModellingWorkflow")


def test_a_workflow_carries_its_name_and_description_in_more_languages() -> None:
    """P-21 (F123): a translation gives both, in one language, stored and read back."""
    item_id = ItemId.generate()
    translated = _workflow(
        translations={"de": {"name": "Personen gewinnen", "description": "Gewinnt Personen."}}
    )
    assert parse_definition(serialise_definition(item_id, translated, LIMITS)).content == translated
    with pytest.raises(ValidationError):
        _workflow(translations={"German": {"name": "Personen gewinnen", "description": ""}})
    with pytest.raises(ValidationError):
        _workflow(translations={"de": {"name": "Personen gewinnen"}})


def test_a_translation_is_found_by_language_or_its_primary_language() -> None:
    """P-21: `de-AT` finds the German name; a language the item lacks keeps its own; a search
    matches the words in every language it has."""
    german = {"de": Translation(name="Personen gewinnen", description="Gewinnt Personen.")}
    own = ("Extract persons", "Extracts persons.")
    assert translated(*own, german, "de-AT") == (
        "Personen gewinnen",
        "Gewinnt Personen.",
        None,
        None,
        None,
    )
    assert translated(*own, german, "fr") == (*own, None, None, None)
    # Tags compare without regard to case, as content negotiation lowercases them (Sol S4).
    austrian = {"de-AT": Translation(name="Personen erheben", description="Erhebt Personen.")}
    assert translated(*own, {**german, **austrian}, "de-at")[0] == "Personen erheben"
    assert translated(*own, german, None) == (*own, None, None, None)
    assert "Personen gewinnen" in every_text(*own, german)


def test_a_step_type_must_extend_dmwp_step_or_its_own_kind() -> None:
    def typed(*iris: str) -> ProcessContent:
        definition = REVIEW_STEP.definition.model_copy(update={"types": iris})
        return REVIEW_STEP.model_copy(update={"definition": definition})

    assert _problems(typed(f"{EX}ExpertReview", f"{EX}AnyStep")) == {}
    assert _problems(typed(f"{EX}AgentOnly")) == {
        "content.definition.types.0": (
            "The class extends dmwp:AgentStepDefinition, which is another kind of item."
        )
    }


def test_a_workflow_source_is_another_workflows_exact_version() -> None:
    own = ItemId.generate()
    unknown = VersionRef(item_id=ItemId.generate(), version=GitObjectId("9" * 40))
    sources: list[JsonValue] = [
        str(SOURCE),
        str(PROMPT),
        str(unknown),
        f"{own}@{'5' * 40}",
        str(ENTRY),
    ]
    problems = _problems(_workflow(derived_from=sources), item_id=own)
    assert problems == {
        "content.derived_from.1": "The reference names a prompt, not a workflow.",
        "content.derived_from.2": UNRESOLVED_REFERENCE,
        "content.derived_from.3": "A Workflow is not derived from itself.",
    }


def test_a_step_source_is_another_steps_exact_version_and_unset_keeps_the_file() -> None:
    """Spec: FR-WF-7, PK-12 brief item 3: a step records the exact step versions it was
    derived from, checked like a Workflow's; a step without it keeps its bytes."""
    own = ItemId.generate()
    sources = (str(STEP), str(PROMPT), f"{own}@{'5' * 40}")
    definition = REVIEW_STEP.definition.model_copy(update={"derived_from": sources})
    derived = REVIEW_STEP.model_copy(update={"definition": definition})
    assert _problems(derived, item_id=own) == {
        "content.definition.derived_from.1": "The reference names a prompt, not a step.",
        "content.definition.derived_from.2": "A step is not derived from itself.",
    }
    plain = serialise_definition(own, REVIEW_STEP, LIMITS)
    assert b"derived_from" not in plain
    assert parse_definition(plain).content == REVIEW_STEP
