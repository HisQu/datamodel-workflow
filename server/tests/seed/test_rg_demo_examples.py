"""RG's demo examples (`server/seed/rg/rg-derived/rg-demo-examples`), Johannes 3 Nov 13:53: "it is
sufficient for now (I know it is a shortcut) to just hard code those examples for a set of demo
workflows. For the demo workflows, use always these three examples."

A seed loaded into the existing RG project: Daniel Motz's three worked vitae as few-shot example
items, a step derived from the library's "Extract instance data from the entry" whose agent
reads them on demand through RG's skill (18:44, "not hard dump"), and the demo Workflows that
run it. The ranked path through the corpus index stays as the library has it. No RG text is in
this file.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
from rdflib import RDF, Graph, Namespace

from dmw.content.domain.project_items import FewShotExampleVersion, ProcessItemVersion
from dmw.content.process.definition_rules import (
    DefinitionContext,
    EditedDefinition,
    ResolvedItem,
    require_valid_definitions,
)
from dmw.content.process.definition_values import PinnedItemSelector
from dmw.content.process.prompts import PromptContent
from dmw.content.process.requirements import AtLeastRequirement
from dmw.content.process.selectors import FewShotExamplesSelector
from dmw.content.process.skills import SkillContent
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import (
    AgentStepDefinition,
    HumanStepDefinition,
    SkillUseMode,
    StepContent,
)
from dmw.content.process.workflows import StepUse, WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.seeding import read_process_seed
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import definitions_of, loaded_items
from tests.seed.seed_files import content_defaults, item_file_codec

if TYPE_CHECKING:
    from dmw.content.project.item_contents import FewShotExampleContent
    from dmw.kernel.refs import VersionRef

SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
DEMO: Final = SEEDS / "rg" / "rg-derived" / "rg-demo-examples"
DEMO_ITEMS: Final = DEMO / "items"
RG_LAYERS: Final = (SEEDS / "rg" / "items", SEEDS / "rg" / "rg-derived" / "items")
LIBRARY_ITEMS: Final = SEEDS / "library" / "items"
EXTRACTION_NEW: Final = "01a19d9d-f145-73fd-a634-177940a5c90e"
"""The library's "Extraction: extract a unit's instance data (new)"."""
LIBRARY_EXTRACTION: Final = "01a19d9d-f145-73fd-a634-1778639ef92f"
"""The library's "Extraction: extract instance data", whose acceptance is in the same Run."""
DEMO_EXTRACTION: Final = "01a1a183-07d5-712c-83c5-d3fd193ef4f5"
"""RG's "Extract a regest's instance data (demo)"."""
LIBRARY_EXTRACT_STEP: Final = "01a15e6f-347c-74c0-bd8c-5e88ab740cb7"
"""The library's "Extract instance data from the entry", which it runs."""
DANIELS_VITAE: Final = ("RG III 01482", "RG VI 02029", "RG IX 00185")
VITAE_SKILL_ON_LIVE: Final = "372ab949728940dff5366b27e8261207314787e4"
"""The "rg-worked-vitae" version the 4 Nov D-7 load left on live RG, read there on 30 Nov (the
seed's version from 88c8afa68 on): what `rg-extraction-skill` may replace."""
DEMO_EXTRACT_STEP: Final = "01a1a183-07d5-712c-83c5-d3fc2fb8093b"
"""RG's "Extract instance data with Daniel's worked vitae (demo)"."""
ON_LIVE: Final = {
    DEMO_EXTRACT_STEP: "7f3a86b7be9c602713a343174130e17aaec42497",
    DEMO_EXTRACTION: "ebc3cb0a1522d1e8063c75728ede8b4ae8ddc81b",
}
"""The demo's extract step and Extraction as live RG holds them (b89's D-7, 5 Nov)."""
PROFILE_EXTRACTION: Final = "01a22fb1-c128-7108-8e5f-a00b920dbbf4"
"""RG's "Extract a regest's instance data with the extraction profile"."""
PROFILE_EXTRACT_STEP: Final = "01a22fb1-c128-7108-8e5f-a00c68d2a943"
"""Its extract step, "Extract instance data with the extraction profile"."""
PROFILE_REFERENCE: Final = "01a22fd1-2344-7052-b2ba-9f2afab367d7"
"""RG's artifact "Extraction profile for the Repertorium Germanicum", the skill's reference."""
CHECKED_TERMS: Final = (
    "fco:ExplicitMention",
    "fco:surfaceForm",
    "fco:refersToEntityAttestation",
    "fco:EntityAttestation",
    "fco:attestsEntity",
    "fco:hasCoherenceContext",
    "prov:wasDerivedFrom",
)
"""The terms the profile's shapes check an extraction for (its rules 1.3, 4.4, 5.1, 5.2)."""
OA_EXACT: Final = pyoxigraph.NamedNode("http://www.w3.org/ns/oa#exact")
RDF_TYPE: Final = pyoxigraph.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
MODEL_NAMESPACES: Final = (
    "https://hisqu.de/fco#",
    "https://hisqu.de/fcx#",
    "https://hisqu.de/rgo#",
    "http://www.w3.org/2006/time#",
)
"""Daniel's stack and OWL-Time, in which FCX's date records are written (fcx:dateRecord)."""
OA: Final = Namespace("http://www.w3.org/ns/oa#")
FCO: Final = Namespace("https://hisqu.de/fco#")
C4O: Final = Namespace("http://purl.org/spar/c4o/")


def _examples() -> dict[VersionRef, FewShotExampleContent]:
    return {
        item.version.reference: item.version.content
        for item in loaded_items(DEMO_ITEMS)
        if isinstance(item.version, FewShotExampleVersion)
    }


def _demo_step() -> tuple[VersionRef, AgentStepDefinition]:
    [(reference, content)] = [
        (reference, content)
        for reference, content in definitions_of(loaded_items(DEMO_ITEMS)).items()
        if isinstance(content, StepContent)
        and isinstance(content.definition, AgentStepDefinition)
        and str(reference.item_id) == DEMO_EXTRACT_STEP
    ]
    assert isinstance(content.definition, AgentStepDefinition)
    return reference, content.definition


def _workflow(layer: Path, item_id: str | None = None) -> WorkflowContent:
    [flow] = [
        content
        for reference, content in definitions_of(loaded_items(layer)).items()
        if isinstance(content, WorkflowContent)
        and (item_id is None or str(reference.item_id) == item_id)
    ]
    return flow


def test_the_seed_only_adds_items_to_rg() -> None:
    seed = read_process_seed(DEMO)
    assert [layer.name for layer in seed.layers] == ["items"]
    assert (seed.corpus, seed.history, seed.libraries, seed.retired) == (None, (), (), ())
    assert {item.kind for item in seed.items} == {
        ProjectItemKind.ARTIFACT,
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        ProjectItemKind.PROMPT,
        ProjectItemKind.SKILL,
        ProjectItemKind.STEP,
        ProjectItemKind.WORKFLOW,
    }
    others = {item.version.reference.item_id for item in loaded_items(LIBRARY_ITEMS, *RG_LAYERS)}
    assert not {item.file.item_id for item in seed.items} & others


def test_each_item_is_stored_as_written_so_the_pins_to_it_resolve() -> None:
    codec = item_file_codec()
    items = loaded_items(DEMO_ITEMS)
    assert len(items) == len(DANIELS_VITAE) + 11, (
        "three examples, the extraction step, its skill, Demo 1's propose and review steps,"
        " two Workflows, the extraction profile's skill, reference, Workflow, step and the"
        " step's agent instructions"
    )
    for item in items:
        assert isinstance(item.version, FewShotExampleVersion | ProcessItemVersion)
        stored = codec.serialise(item.version.reference.item_id, item.version.content)
        assert stored == item.path.read_bytes(), item.path.name


def test_the_examples_are_daniels_three_vitae_outside_every_ranked_pool() -> None:
    examples = _examples().values()
    assert sorted(content.name.split(":")[0] for content in examples) == sorted(DANIELS_VITAE)
    for content in examples:
        assert content.tags == ("demo",), "the library's pools read the tags abox and modelling"
        assert content.expected_violations is None


def test_each_example_uses_only_the_bound_model_and_quotes_its_input() -> None:
    declared = {
        quad.subject.value
        for layer in RG_LAYERS
        for module in (layer / "ontology-modules").glob("*.ttl")
        for quad in pyoxigraph.parse(module.read_bytes(), format=pyoxigraph.RdfFormat.TURTLE)
        if isinstance(quad.subject, pyoxigraph.NamedNode)
    }
    for content in _examples().values():
        graph = list(
            pyoxigraph.parse(content.output_turtle.encode(), format=pyoxigraph.RdfFormat.TURTLE)
        )
        terms = {quad.predicate for quad in graph} | {quad.object for quad in graph}
        undeclared = {
            term.value
            for term in terms
            if isinstance(term, pyoxigraph.NamedNode)
            and term.value.startswith(MODEL_NAMESPACES)
            and term.value not in declared
        }
        assert not undeclared, (content.name, sorted(undeclared))
        assert not [quad for quad in graph if "example.org" in str(quad)], content.name
        quotes = [quad.object.value for quad in graph if quad.predicate == OA_EXACT]
        assert quotes, content.name
        assert [quote for quote in quotes if quote not in content.input_text] == [], content.name


def test_each_example_anchors_its_quotes_and_groups_its_attestations() -> None:
    """RG's conventions (modelling-conventions.md, Entities): each quote beside a 0-based
    position over its fragment's text, and an entity evidence set per attested entity."""
    for content in _examples().values():
        graph = Graph().parse(data=content.output_turtle, format="turtle")
        targets = list(graph.subjects(RDF.type, OA.SpecificResource))
        assert targets, content.name
        for target in targets:
            fragment = str(graph.value(graph.value(target, OA.hasSource), C4O.hasContent))
            selectors = list(graph.objects(target, OA.hasSelector))
            [quote] = [s for s in selectors if (s, RDF.type, OA.TextQuoteSelector) in graph]
            [position] = [s for s in selectors if (s, RDF.type, OA.TextPositionSelector) in graph]
            start, end = (int(str(graph.value(position, edge))) for edge in (OA.start, OA.end))
            assert fragment[start:end] == str(graph.value(quote, OA.exact)), content.name
        grouped = set(graph.objects(None, FCO.hasEvidenceAttestation))
        attested = set(graph.subjects(RDF.type, FCO.EntityAttestation))
        assert attested <= grouped, (content.name, sorted(map(str, attested - grouped)))


def test_the_demo_step_reads_the_three_examples_on_demand_through_its_skill() -> None:
    """Johannes, 3 Nov 18:44: "make sure the agent can use them by same way it pulls skills or
    tools into its context not hard dump … Same as it has access to the ontology it can also use
    tools to take input feom examples". At 13:53: "For the demo workflows, use always these three
    examples." So no example is pinned in the prompt: the step requests RG's skill, which names
    exactly Daniel's three demo vitae, and has the tools that find and read them. Measured
    against the pinned route on two entries on 4 Nov (A/B, d2): the same claims, dates and
    passages, with fewer input tokens."""
    _, step = _demo_step()
    assert [str(reference).split("@")[0] for reference in step.derived_from or ()] == [
        LIBRARY_EXTRACT_STEP
    ]
    pinned = [
        source
        for source in step.placeholders.values()
        if isinstance(source, SelectorSource)
        and isinstance(source.selector, FewShotExamplesSelector)
    ]
    assert pinned == [], "no example in the prompt"
    assert {"find_process_items", "read_process_item"} <= set(step.tools.dmw)
    skills = {
        str(item.version.reference): item.version.content
        for item in loaded_items(DEMO_ITEMS)
        if isinstance(item.version, ProcessItemVersion)
        and isinstance(item.version.content, SkillContent)
    }
    [use] = step.skills
    assert use.use is SkillUseMode.REQUESTED
    skill = skills[use.skill]
    names = [content.name for content in _examples().values()]
    assert all(name in skill.body for name in names), "the skill names the three by name"
    others = [
        item.version.content.name
        for item in loaded_items(*RG_LAYERS)
        if isinstance(item.version, FewShotExampleVersion)
    ]
    assert not [name for name in others if name in skill.body], "and no other example"
    assert "few_shot_example" in skill.body
    [context] = [r for r in step.requirements if r.capability == "context_tokens"]
    assert isinstance(context, AtLeastRequirement)
    assert step.context_compaction is not None
    budget = step.context_compaction.parameters["maximum_input_tokens"]
    assert isinstance(budget, int)
    assert context.at_least >= budget


def test_the_demo_extraction_ends_in_one_acceptance_of_its_result_in_the_same_run() -> None:
    """The demo design (DS-3, 3 Nov): select the slice, extract with Daniel's vitae, check,
    then one human stop, "Accept the knowledge data", bound to the extraction's result in the
    same Run, as the library's Extraction binds its vita review. No ranking through the corpus
    index, and no separate review before the acceptance."""
    step_reference, _ = _demo_step()
    flow = _workflow(DEMO_ITEMS, DEMO_EXTRACTION)
    unit, library = (
        {
            use.key: use.step
            for use in _workflow(LIBRARY_ITEMS, item_id).steps
            if isinstance(use, StepUse)
        }
        for item_id in (EXTRACTION_NEW, LIBRARY_EXTRACTION)
    )
    uses = [use for use in flow.steps if isinstance(use, StepUse)]
    assert len(uses) == len(flow.steps), "no sub-workflow: the ranking was one"
    assert [(use.key, use.step) for use in uses] == [
        ("context", unit["context"]),
        ("extract", str(step_reference)),
        ("check", unit["check"]),
        ("accept", library["review_vita"]),
    ]
    steps = {
        str(reference): content
        for reference, content in definitions_of(loaded_items(LIBRARY_ITEMS, DEMO_ITEMS)).items()
        if isinstance(content, StepContent)
    }
    human = [use.key for use in uses if isinstance(steps[use.step].definition, HumanStepDefinition)]
    assert human == ["accept"]
    bindings = {
        slot: (binding.from_step, binding.part) for slot, binding in uses[-1].input_bindings.items()
    }
    assert bindings == {"result": ("extract", "result")}
    assert {(condition.kind, condition.step) for condition in flow.outcome_conditions or ()} == {
        ("check_passes", "check"),
        ("choice_made", "accept"),
    }
    assert "examples" not in uses[1].input_bindings
    assert not [
        declared
        for declared in flow.declared_inputs or ()
        if str(declared.destination).startswith("examples.")
    ]
    assert [str(reference).split("@")[0] for reference in flow.derived_from or ()] == [
        EXTRACTION_NEW,
        LIBRARY_EXTRACTION,
    ]
    names = [flow.name, *(translation.name for translation in (flow.translations or {}).values())]
    assert all("demo" in str(name).lower() for name in names), names


def test_the_demo_step_reads_rgs_conventions_which_say_how_a_date_is_written() -> None:
    """Johannes, 3 Nov 15:29 ("it told us no date time is in"): an extraction writes a regest's
    date with its OWL-Time parts only when its context says how. RG's modelling conventions do
    (rule 2.9), so the demo step reads them as its extraction guideline. On a sandbox at the live
    commit, Runs on RG III 01213 wrote time:year, time:month and time:day 2 of 2 times with
    them, 0 of 2 with the annotation guideline."""
    extraction = DEMO_ITEMS / "steps" / "extract-instance-data-with-daniels-worked-vitae-demo.json"
    step = json.loads(extraction.read_text(encoding="utf-8"))
    role = step["placeholders"]["guideline"]["selector"]["item"]["role"]
    artifacts = SEEDS / "rg" / "items" / "artifacts"
    bindings = json.loads((artifacts / "rg-bindings.json").read_text(encoding="utf-8"))
    conventions = (artifacts / "modelling-conventions.md").read_text(encoding="utf-8")

    assert f"item_id: {bindings['content']['roles'][role]}" in conventions
    for term in ("fcx:dateRecord", "time:hasTRS", "time:year", "time:month", "time:day"):
        assert term in conventions, term


def test_definitions_pass_the_cross_item_checks_with_rg_and_the_library() -> None:
    items = loaded_items(LIBRARY_ITEMS, *RG_LAYERS, DEMO_ITEMS)
    contents = definitions_of(items)
    kinds = {item.version.reference: item.version.kind for item in items}
    edited = [
        EditedDefinition(edit_index=index, item_id=reference.item_id, content=content)
        for index, (reference, content) in enumerate(
            definitions_of(loaded_items(DEMO_ITEMS)).items()
        )
    ]
    existing = {(item.version.kind, item.version.reference.item_id) for item in items}

    def resolve(reference: VersionRef) -> ResolvedItem | None:
        kind = kinds.get(reference)
        return None if kind is None else ResolvedItem(kind=kind, definition=contents.get(reference))

    require_valid_definitions(
        edited,
        DefinitionContext(
            resolve=resolve,
            item_exists=lambda kind, item_id: (kind, item_id) in existing,
            catalogue=ThreadsStepCatalogue(),
            maximum_workflow_depth=content_defaults()["maximum_workflow_depth"],
        ),
    )


def test_the_extraction_skill_seed_adds_the_profile_workflow_made_from_the_demo() -> None:
    """Johannes, 30 Nov 14:36: the demo Extraction "but with an added skill"; 16:04: point 5 of
    the worked-vitae skill fixed; 1 Dec 04:36: the Workflow installed, made out of the old demo;
    05:12: the skill condensed, agnostic, "without loosing functionality", the full profile its
    reference. `rg-extraction-skill` adds the
    profile's skill and a copy of the demo Extraction, derived from it, whose own extract step
    (derived from the demo's) requests both skills; it moves the worked-vitae skill and the demo
    that pins it only over the versions the server holds, and touches nothing else."""
    items = {str(item.file.item_id): item for item in read_process_seed(DEMO).items}
    skills = {
        skill.name: (item, skill)
        for item in items.values()
        if isinstance(skill := item.file.content, SkillContent)
    }
    (profile, profile_skill) = skills["rg-extraction-profile"]
    (vitae, vitae_skill) = skills["rg-worked-vitae"]
    demo_flow, new_flow = (items[key].file.content for key in (DEMO_EXTRACTION, PROFILE_EXTRACTION))
    demo_step, new_step = (
        items[key].file.content for key in (DEMO_EXTRACT_STEP, PROFILE_EXTRACT_STEP)
    )
    assert isinstance(demo_flow, WorkflowContent)
    assert isinstance(new_flow, WorkflowContent)
    assert isinstance(demo_step, StepContent)
    assert isinstance(new_step, StepContent)
    assert isinstance(demo_step.definition, AgentStepDefinition)
    assert isinstance(new_step.definition, AgentStepDefinition)

    def version(key: str) -> str:
        return f"{key}@{items[key].blob}"

    (layer,) = read_process_seed(DEMO.parent / "rg-extraction-skill").layers
    assert layer.replaces == {
        str(vitae.file.item_id): VITAE_SKILL_ON_LIVE,
        **ON_LIVE,
        str(profile.file.item_id): None,
        PROFILE_EXTRACTION: None,
        PROFILE_EXTRACT_STEP: None,
        PROFILE_REFERENCE: None,
    }, "added, and the rest only over the server's versions"
    assert new_flow.derived_from == (version(DEMO_EXTRACTION),), "made from the demo"
    assert new_step.definition.derived_from == (version(DEMO_EXTRACT_STEP),)
    assert [use.skill for use in demo_step.definition.skills] == [version(str(vitae.file.item_id))]
    assert [use.skill for use in new_step.definition.skills] == [
        version(str(profile.file.item_id)),
        version(str(vitae.file.item_id)),
    ], "the copy adds the profile"
    steps = {use.key: getattr(use, "step", None) for use in new_flow.steps}
    demo_steps = {use.key: getattr(use, "step", None) for use in demo_flow.steps}
    assert steps == {**demo_steps, "extract": version(PROFILE_EXTRACT_STEP)}, (
        "else the demo's steps"
    )
    assert new_flow.translations is not None
    assert (
        new_flow.translations["de"].name
        == "Instanzdaten eines Regests mit dem Extraktionsprofil gewinnen"
    )
    assert "fco:ExplicitMention" in vitae_skill.body, "point 5 keeps the mentions"
    assert "`rg-extraction-profile`" in vitae_skill.body
    assert [(file.path, getattr(file, "artifact", None)) for file in profile_skill.files] == [
        ("references/extraction-profile.md", PinnedItemSelector(version=version(PROFILE_REFERENCE)))
    ], "the full profile is the skill's reference, read on demand"
    reference = items[PROFILE_REFERENCE].content.decode("utf-8")
    assert "# Extraction profile for the Repertorium Germanicum" in reference
    assert [term for term in CHECKED_TERMS if term not in profile_skill.body] == [], (
        "nothing the checks need is lost"
    )
    assert "Daniel" not in profile_skill.body, "agnostic (Johannes, 1 Dec 05:12)"


ON_LIVE_AFTER_THE_SKILL: Final = {
    DEMO_EXTRACT_STEP: "d60a327067592551c25f1efafe7798d3b7c3c4e1",
    DEMO_EXTRACTION: "fe12e5eae34418a2cfd11496264b3fdb91d70d41",
    "01a22cff-95df-7752-a465-42b6ad2cbc33": "5f6f32b7d56768b458477b56dd75c5642d13715c",
    PROFILE_EXTRACTION: "4ddcd1248dd7746353ccbdecd994c71d205e86bd",
    PROFILE_EXTRACT_STEP: "5ab908f6dca19c1ec3fe9e95293cbae07637c89a",
}
"""What `rg-extraction-skill` left on live RG on 1 Dec 06:42 (4 added, 3 replaced, then 7 already
there): what `rg-extraction-draft` may replace."""
LIBRARY_EXTRACT_PROMPT: Final = "01a15e6f-2e31-773e-9a68-1b6f20fd571d"
"""The library's "Extract instance data from the entry" prompt, which both RG extract steps pin."""
RG_ENTRY: Final = re.compile(r"\bRG [IVX]+ \d{5}\b")


def test_the_draft_seed_moves_both_extractions_to_the_checked_draft_and_names_no_entry() -> None:
    """Johannes, 1 Dec 07:29: the agent saves its output in a file, corrects it and submits it
    "when it was checked and is ready by its own standards" (threads.md T-3b); 08:14: the skill
    names no real RG entry. Both RG extract steps pin the library's current extract prompt, which
    asks for the draft; the profile's step has agent instructions of its own, sent as written;
    the skill checks the draft before it submits. `rg-extraction-draft` moves exactly these over
    live's versions and adds the instructions."""
    items = {str(item.file.item_id): item for item in read_process_seed(DEMO).items}
    [library_prompt] = [
        item.version.reference
        for item in loaded_items(LIBRARY_ITEMS)
        if str(item.version.reference.item_id) == LIBRARY_EXTRACT_PROMPT
    ]
    steps = [items[key].file.content for key in (DEMO_EXTRACT_STEP, PROFILE_EXTRACT_STEP)]
    definitions = [step.definition for step in steps if isinstance(step, StepContent)]
    demo, profile = definitions
    assert isinstance(demo, AgentStepDefinition)
    assert isinstance(profile, AgentStepDefinition)
    assert [demo.prompt, profile.prompt] == [str(library_prompt)] * 2, (
        "both pin the library's current extract prompt"
    )
    assert demo.agent_instructions is None
    assert profile.agent_instructions is not None
    instructions_id = profile.agent_instructions.split("@")[0]
    instructions = items[instructions_id].file.content
    assert isinstance(instructions, PromptContent)
    assert instructions.template().placeholder_names == frozenset(), "sent as written"
    library_text = next(
        item.version.content
        for item in loaded_items(LIBRARY_ITEMS)
        if isinstance(item.version, ProcessItemVersion) and item.version.reference == library_prompt
    )
    assert isinstance(library_text, PromptContent)
    skill = next(
        item.file.content
        for item in items.values()
        if isinstance(item.file.content, SkillContent)
        and item.file.content.name == "rg-extraction-profile"
    )
    for text in (instructions.text, skill.body, library_text.text):
        assert "check_instance_data" in text, "check before submitting"
        assert "`prefixes`" not in text, "the inline arguments are gone"
    for text in (instructions.text, skill.body):
        assert RG_ENTRY.search(text) is None, "agnostic (Johannes, 1 Dec 08:14)"

    (layer,) = read_process_seed(DEMO.parent / "rg-extraction-draft").layers
    assert layer.replaces == {**ON_LIVE_AFTER_THE_SKILL, instructions_id: None}
