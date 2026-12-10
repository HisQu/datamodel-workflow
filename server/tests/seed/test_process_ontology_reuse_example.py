"""The reuse examples (docs/evaluation/reuse-example, package reuse-example):
(1) Harbour Lab, a fictional team's LLM pipeline records; and (2) the published DeepHealth
digital pathology Provenance Run Crate (`deephealth/ro-crate-metadata.json`, MIT licence,
CRS4 / Workflow Run RO-Crate). Both map to the process ontology's core terms, `dmwt:`, and
PROV-O, then validate against the published shapes and audit questions with rdflib, pySHACL
and owlrl alone (no DMW code imported).
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import RDFS, Graph, URIRef

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]
EXAMPLE: Final = REPOSITORY / "docs/evaluation/reuse-example"
ONTOLOGY: Final = REPOSITORY / "server/src/dmw/content/process/graph/dmw-process.ttl"
SHAPES: Final = tuple(
    REPOSITORY / "server/seed/library/items/shapes" / name
    for name in ("dmw-process-shapes.ttl", "dmw-process-cardinalities.ttl")
)
PUBLISHED_QUESTIONS: Final = REPOSITORY / "server/seed/library/items/competency-questions"
DMWP: Final = "https://w3id.org/hisqu/dmw/process#"
DMWT: Final = "https://w3id.org/hisqu/dmw/terms#"
CORE: Final = URIRef("https://w3id.org/hisqu/dmw/process")
LAB: Final = "https://harbour-lab.example.org/"


def _script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"reuse_example_{name}", EXAMPLE / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MAPPING: Final = _script("map_records")
ROCRATE: Final = _script("map_rocrate")
AUDIT: Final = _script("audit")
DEEPHEALTH: Final = "https://deephealth-crate.example.org/"


def lab(path: str) -> str:
    return LAB + path


P3, P4 = lab("pipelines/harbour-arrivals/3"), lab("pipelines/harbour-arrivals/4")
EXTRACT_V1 = lab("pipelines/harbour-arrivals/steps/extract/5bcdcf4405ad")
EXTRACT_V2 = lab("pipelines/harbour-arrivals/steps/extract/2ad686926b19")
NORMALISE = lab("pipelines/harbour-arrivals/steps/normalise/823e2e38deb0")
PROMPT_V1, PROMPT_V2 = lab("prompts/extract-arrivals/v1"), lab("prompts/extract-arrivals/v2")
TOOL = lab("tools/normalise_dates/0.3.1")
RESULT_7, RESULT_8 = (
    lab("files/out/run-0007/arrivals.jsonl"),
    lab("files/out/run-0008/arrivals.jsonl"),
)
EXTRACT_7, NORMALISE_7 = lab("runs/run-0007/steps/extract"), lab("runs/run-0007/steps/normalise")
EXTRACT_8, NORMALISE_8 = lab("runs/run-0008/steps/extract"), lab("runs/run-0008/steps/normalise")
OMAR, RUN_8 = lab("people/omar"), lab("runs/run-0008")

USES_DIRECTLY: Final = {(P3, EXTRACT_V1), (P3, NORMALISE), (P4, EXTRACT_V2), (P4, NORMALISE)}
RELIES_ON: Final = USES_DIRECTLY | {(P3, PROMPT_V1), (P3, TOOL), (P4, PROMPT_V2), (P4, TOOL)}
PLATFORM_TERMS: Final = {
    DMWP + name
    for name in (
        "stepRole", "MainStep", "startMode", "AutomaticStart",
        "sessionMode", "IsolatedSession", "hasModelUse", "NoneModelUse",
    )
}  # fmt: skip
STYLE_WARNINGS: Final = {
    (
        "Warning",
        plan,
        "PS-5: a Workflow or step name is in sentence case and at most 60 characters.",
    )
    for plan in (P3, P4)
}


@pytest.fixture(scope="module")
def records() -> dict[str, object]:
    return MAPPING.read_records(EXAMPLE / "records")  # type: ignore[no-any-return]


@pytest.fixture(scope="module")
def ontology() -> Graph:
    return AUDIT.load(ONTOLOGY)  # type: ignore[no-any-return]


@pytest.fixture(scope="module")
def shapes() -> Graph:
    return AUDIT.load(*SHAPES)  # type: ignore[no-any-return]


@pytest.fixture(scope="module")
def mapped(records: dict[str, object]) -> Graph:
    return MAPPING.map_records(records)  # type: ignore[no-any-return]


@pytest.fixture(scope="module")
def broken(records: dict[str, object]) -> Graph:
    return MAPPING.broken_copy(records, platform_defaults=True)  # type: ignore[no-any-return]


def _ask(graph: Graph, name: str) -> set[tuple[str | None, ...]]:
    return AUDIT.answers(graph, AUDIT.queries(EXAMPLE / "queries")[name])  # type: ignore[no-any-return]


def _dmw_terms(graph: Graph) -> set[str]:
    return {str(node) for triple in graph for node in triple if str(node).startswith(DMWP)}


def test_the_mapping_needs_only_core_terms_and_four_dmw_terms_activity_types(
    mapped: Graph, records: dict[str, object], ontology: Graph
) -> None:
    """The team's records map to the core module alone; approvals, merges and acceptances are
    typed with DMW terms IRIs, as DMW's own provenance types them (finding R2). Only the
    process shapes' four platform properties, with one value each, need the platform module."""
    core = {str(term) for term in ontology.subjects(RDFS.isDefinedBy, CORE)}
    dmwt = {str(node) for triple in mapped for node in triple if str(node).startswith(DMWT)}
    with_defaults = MAPPING.map_records(records, platform_defaults=True)

    assert _dmw_terms(mapped) - core == set()
    assert dmwt == {DMWT + name for name in ("Approval", "Merge", "Acceptance", "CuratorRole")}
    assert _dmw_terms(with_defaults) - _dmw_terms(mapped) == PLATFORM_TERMS


def test_the_core_only_graph_fails_the_process_shapes_only_on_platform_properties(
    mapped: Graph, ontology: Graph, shapes: Graph
) -> None:
    """Finding R1: the published process shapes require four platform-module properties, so a
    graph in core terms alone gets one violation per workflow step, agent step and tool, and
    PS-15's warning on each pipeline version, which reads the platform's step role."""
    steps = [f"{plan}/steps/{key}" for plan in (P3, P4) for key in ("extract", "normalise")]
    role = "A workflow step is a main step or an input step."
    start = (
        "A workflow step placing a step definition has a start mode; one placing a Workflow "
        "has none (V22)."
    )
    session = "An agent step runs in the Thread's session or an isolated one."
    model_use = f"Less than 1 values on <{TOOL}>->dmwp:hasModelUse"
    no_main_step = (
        "PS-15: this Workflow has no main step; mark the steps of its main pipeline main."
    )

    assert AUDIT.shape_results(mapped, ontology, shapes) == STYLE_WARNINGS | {
        *(("Violation", step, role) for step in steps),
        *(("Violation", step, start) for step in steps),
        *(("Violation", step, session) for step in (EXTRACT_V1, EXTRACT_V2)),
        ("Violation", TOOL, model_use),
        *(("Warning", plan, no_main_step) for plan in (P3, P4)),
    }


def test_the_shapes_pass_with_the_platform_values_and_fail_on_the_broken_copy(
    records: dict[str, object], broken: Graph, ontology: Graph, shapes: Graph
) -> None:
    """With the four platform values the mapped graph has no violation, only the house-style
    warning on the team's lower-case pipeline name. The broken copy's prompt version without
    its item is a violation; its run that sent an unpinned prompt is not (finding R3)."""
    complete = MAPPING.map_records(records, platform_defaults=True)
    unregistered = str(MAPPING.UNREGISTERED_PROMPT)

    assert AUDIT.shape_results(complete, ontology, shapes) == STYLE_WARNINGS
    assert AUDIT.shape_results(broken, ontology, shapes) == STYLE_WARNINGS | {
        ("Violation", unregistered, f"Less than 1 values on <{unregistered}>->dmwp:versionOf")
    }


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("q1-uses-directly", USES_DIRECTLY),
        ("q2-relies-on", RELIES_ON),
        (
            "q4-run-against-plan",
            {
                (EXTRACT_7, EXTRACT_V1, EXTRACT_V1), (EXTRACT_7, PROMPT_V1, PROMPT_V1),
                (NORMALISE_7, NORMALISE, NORMALISE), (NORMALISE_7, TOOL, TOOL),
                (EXTRACT_8, EXTRACT_V2, EXTRACT_V2), (EXTRACT_8, PROMPT_V2, PROMPT_V2),
                (NORMALISE_8, NORMALISE, NORMALISE), (NORMALISE_8, TOOL, TOOL),
            },
        ),
    ],
)  # fmt: skip
def test_each_question_answers_the_same_with_and_without_a_reasoner(
    name: str, expected: set[tuple[str, ...]], mapped: Graph, ontology: Graph
) -> None:
    """The reasoned query on the OWL 2 RL closure and the property-path query on the data as
    written, with no ontology loaded, give the same complete answer."""
    assert _ask(AUDIT.closure(mapped, ontology), name) == expected
    assert _ask(mapped, f"{name}.paths") == expected


def test_the_path_forms_spell_out_every_core_sub_property(ontology: Graph) -> None:
    """A path query stays equal to its reasoned query only while it names every core
    sub-property the reasoner would follow, a part relation read backwards with `^`; a new
    one in the ontology fails here."""
    queries = AUDIT.queries(EXAMPLE / "queries")
    parts = (("usesDirectly", ""), ("hasPart", ""), ("isPartOf", "^"))
    for name, parents in {
        "q1-uses-directly.paths": parts,
        "q2-relies-on.paths": (*parts, ("reliesOn", "")),
        "q4-run-against-plan.paths": (("pins", ""),),
    }.items():
        named = set(re.findall(r"\^?dmwp:\w+", queries[name]))
        for parent, direction in parents:
            subs = ontology.transitive_subjects(RDFS.subPropertyOf, URIRef(DMWP + parent))
            core = {
                direction + "dmwp:" + str(sub).removeprefix(DMWP)
                for sub in subs
                if (sub, RDFS.isDefinedBy, CORE) in ontology
            }
            assert core - named == set(), (name, parent)


@pytest.mark.parametrize("name", ["q1-uses-directly", "q2-relies-on"])
def test_the_path_forms_follow_a_part_stated_from_the_part(name: str, ontology: Graph) -> None:
    """A whole uses what its part uses, also when the data states the part's dmwp:isPartOf
    and not the whole's dmwp:hasPart: both forms answer alike on such data."""
    data = Graph().parse(
        format="turtle",
        data=f"""@prefix dmwp: <{DMWP}> .
        <{lab("plan")}> a dmwp:Workflow .
        <{lab("part")}> dmwp:isPartOf <{lab("plan")}> ; dmwp:usesPrompt <{lab("prompt")}> .""",
    )
    expected = {(lab("plan"), lab("prompt"))}

    assert _ask(AUDIT.closure(data, ontology), name) == expected
    assert _ask(data, f"{name}.paths") == expected


def test_results_trace_to_prompt_versions_and_the_accepted_result_to_its_approvals(
    mapped: Graph,
) -> None:
    """Q3 and Q5 need PROV-O alone: each result's prompt version, and for the accepted result
    who accepted it and who approved what its run followed and used, before the run; the tool
    version has no recorded review."""
    assert _ask(mapped, "q3-results-of-a-prompt-version") == {
        (PROMPT_V1, RESULT_7),
        (PROMPT_V2, RESULT_8),
    }
    assert _ask(mapped, "q5-accepted-result-trail") == {
        (RESULT_8, OMAR, RUN_8, P4, OMAR, "true"),
        (RESULT_8, OMAR, RUN_8, PROMPT_V2, OMAR, "true"),
        (RESULT_8, OMAR, RUN_8, TOOL, None, None),
    }


def test_the_questions_show_the_broken_run_and_its_unreviewed_prompt(
    broken: Graph, ontology: Graph
) -> None:
    """In the broken copy run-0008 sent prompt v1 under pipeline version 4, which pins v2: Q4
    shows it with and without a reasoner, Q3 attributes its result to v1, and Q5 shows that
    no approval covers what the accepted result was made with."""
    expected = {
        (EXTRACT_7, EXTRACT_V1, EXTRACT_V1), (EXTRACT_7, PROMPT_V1, PROMPT_V1),
        (NORMALISE_7, NORMALISE, NORMALISE), (NORMALISE_7, TOOL, TOOL),
        (EXTRACT_8, EXTRACT_V2, EXTRACT_V1), (EXTRACT_8, PROMPT_V2, PROMPT_V1),
        (NORMALISE_8, NORMALISE, NORMALISE), (NORMALISE_8, TOOL, TOOL),
    }  # fmt: skip

    assert _ask(AUDIT.closure(broken, ontology), "q4-run-against-plan") == expected
    assert _ask(broken, "q4-run-against-plan.paths") == expected
    assert _ask(broken, "q3-results-of-a-prompt-version") == {
        (PROMPT_V1, RESULT_7),
        (PROMPT_V1, RESULT_8),
    }
    assert _ask(broken, "q5-accepted-result-trail") == {
        (RESULT_8, OMAR, RUN_8, P4, OMAR, "true"),
        (RESULT_8, OMAR, RUN_8, PROMPT_V1, None, None),
        (RESULT_8, OMAR, RUN_8, TOOL, None, None),
    }


def test_the_published_process_questions_answer_on_the_teams_graph(
    mapped: Graph, ontology: Graph
) -> None:
    """The release publishes each library process question as a query; on the team's graph
    only PCQ-1 has rows (the tool both pipeline versions rely on); the others find nothing
    to report, which here is the correct answer."""
    reasoned = AUDIT.closure(mapped, ontology)
    answers = {
        path.stem: AUDIT.answers(reasoned, json.loads(path.read_text("utf-8"))["sparql"])
        for path in sorted(PUBLISHED_QUESTIONS.glob("*.json"))
    }
    tool = lab("tools/normalise_dates")

    assert answers == {
        "pcq-1-workflows-affected-by-a-tool": {(P3, tool), (P4, tool)},
        "pcq-10-kinds-of-an-item": set(),
        "pcq-2-steps-that-change-the-ontology": set(),
        "pcq-3-items-without-a-curator": set(),
        "pcq-4-pins-of-deprecated-items": set(),
        "pcq-5-unbound-roles": set(),
        "pcq-6-workflows-reading-an-artifact": set(),
        "pcq-7-tools-that-call-a-model": set(),
        "pcq-9-results-of-withdrawn-items": set(),
    }


def _dh(path: str) -> str:
    return DEEPHEALTH + path


DH_WF = _dh("workflows/predictions.cwl/636a2d9051aa")
DH_T_EXT = _dh("tools/extract_tissue.cwl/409159b34b11")
DH_T_CLS = _dh("tools/classify_tumor.cwl/0f504b9b002b")
DH_SD_EXT = _dh("step-definitions/extract_tissue.cwl/409159b34b11")
DH_SD_CLS = _dh("step-definitions/classify_tumor.cwl/0f504b9b002b")
DH_ITEMS: Final = tuple(
    _dh(p)
    for p in (
        "workflows/predictions.cwl",
        "tools/extract_tissue.cwl",
        "tools/classify_tumor.cwl",
        "step-definitions/extract_tissue.cwl",
        "step-definitions/classify_tumor.cwl",
    )
)
DH_VERSIONS: Final = (DH_WF, DH_T_EXT, DH_T_CLS, DH_SD_EXT, DH_SD_CLS)


@pytest.fixture(scope="module")
def deephealth_crate() -> dict[str, object]:
    return ROCRATE.read_crate(EXAMPLE / "deephealth" / "ro-crate-metadata.json")  # type: ignore[no-any-return]


@pytest.fixture(scope="module")
def deephealth(deephealth_crate: dict[str, object]) -> Graph:
    return ROCRATE.map_crate(deephealth_crate)  # type: ignore[no-any-return]


def test_deephealth_mapping_uses_only_core_terms_and_run_activity_types(
    deephealth: Graph, deephealth_crate: dict[str, object], ontology: Graph
) -> None:
    """The Provenance Run Crate maps to core dmwp: terms and dmwt:Run/StepRun alone; no
    approvals, acceptances, or curators are invented. `--platform-defaults` adds only the
    three platform properties required on tool steps and tools (R1)."""
    core = {str(term) for term in ontology.subjects(RDFS.isDefinedBy, CORE)}
    dmwt = {str(node) for triple in deephealth for node in triple if str(node).startswith(DMWT)}
    with_defaults = ROCRATE.map_crate(deephealth_crate, platform_defaults=True)
    tool_platform = PLATFORM_TERMS - {DMWP + "sessionMode", DMWP + "IsolatedSession"}

    assert _dmw_terms(deephealth) - core == set()
    assert dmwt == {DMWT + "Run", DMWT + "StepRun"}
    assert _dmw_terms(with_defaults) - _dmw_terms(deephealth) == tool_platform


def test_deephealth_shapes_separate_r1_platform_requirements_from_crate_gaps(
    deephealth: Graph, deephealth_crate: dict[str, object], ontology: Graph, shapes: Graph
) -> None:
    """Without invented facts, the shapes report both R1's platform-module violations/warning
    and genuine source-format gaps (no lifecycle -> cascades to PS-6 orphans; no item
    descriptions -> PS-1; no tool runtimePlatform; no curators -> PS-12; lower-case names ->
    PS-5; ambiguous multi-placement ParameterConnection for `tissue` -> PS-2 warning)."""
    steps = [
        f"{DH_WF}/steps/{k}"
        for k in ("extract-tissue-low", "extract-tissue-high", "classify-tumor")
    ]
    lifecycle = "An item the graph describes has its lifecycle state."
    desc = "PS-1: every process item version has a description of at most 200 characters."
    curator = "PS-12: nobody curates items of this kind in the project."
    orphan = (
        "PS-6: no active Workflow, step, skill or binding reaches this item, and no active "
        "item is derived from it."
    )
    case = "PS-5: a Workflow or step name is in sentence case and at most 60 characters."
    unused = (
        "PS-2: the tool output tissue of a step is not used by a later step, exported or proposed."
    )
    role = "A workflow step is a main step or an input step."
    start = (
        "A workflow step placing a step definition has a start mode; one placing a Workflow "
        "has none (V22)."
    )
    no_main = "PS-15: this Workflow has no main step; mark the steps of its main pipeline main."
    gap_results = {
        *(("Violation", item, lifecycle) for item in DH_ITEMS),
        *(("Violation", v, desc) for v in DH_VERSIONS),
        *(
            ("Violation", t, f"Less than 1 values on <{t}>->schema:runtimePlatform")
            for t in (DH_T_EXT, DH_T_CLS)
        ),
        *(("Warning", item, curator) for item in DH_ITEMS),
        *(("Warning", v, orphan) for v in (DH_T_EXT, DH_T_CLS, DH_SD_EXT, DH_SD_CLS)),
        *(("Warning", v, case) for v in (DH_WF, DH_SD_EXT, DH_SD_CLS)),
        ("Warning", DH_WF, unused),
    }
    r1_results = {
        *(("Violation", s, role) for s in steps),
        *(("Violation", s, start) for s in steps),
        *(
            ("Violation", t, f"Less than 1 values on <{t}>->dmwp:hasModelUse")
            for t in (DH_T_EXT, DH_T_CLS)
        ),
        ("Warning", DH_WF, no_main),
    }
    with_defaults = ROCRATE.map_crate(deephealth_crate, platform_defaults=True)

    assert AUDIT.shape_results(deephealth, ontology, shapes) == gap_results | r1_results
    assert AUDIT.shape_results(with_defaults, ontology, shapes) == gap_results


def test_deephealth_audit_questions_and_pcqs(deephealth: Graph, ontology: Graph) -> None:
    """Q1, Q2 and Q4 answer identically with and without a reasoner; Q3 (prompts) and Q5
    (approvals/acceptance) are not answerable (0 rows). Among the nine published PCQs, PCQ-1
    finds both tools and PCQ-3 flags all five uncurated items."""
    reasoned = AUDIT.closure(deephealth, ontology)
    q1 = {(DH_WF, DH_SD_EXT), (DH_WF, DH_SD_CLS)}
    q2 = q1 | {(DH_WF, DH_T_EXT), (DH_WF, DH_T_CLS)}
    low = _dh("step-runs/extract-tissue-low/457c80d0-75e8-46d6-bada-b3fe82ea0ef1")
    high = _dh("step-runs/extract-tissue-high/d09a8355-1a14-4ea4-b00b-122e010e5cc9")
    tumor = _dh("step-runs/classify-tumor/ae2163a8-1a2a-4d78-9c81-caad76a72e47")
    q4 = {
        (low, DH_SD_EXT, DH_SD_EXT), (low, DH_T_EXT, DH_T_EXT),
        (high, DH_SD_EXT, DH_SD_EXT), (high, DH_T_EXT, DH_T_EXT),
        (tumor, DH_SD_CLS, DH_SD_CLS), (tumor, DH_T_CLS, DH_T_CLS),
    }  # fmt: skip

    for name, expected in (
        ("q1-uses-directly", q1),
        ("q2-relies-on", q2),
        ("q4-run-against-plan", q4),
    ):
        assert _ask(reasoned, name) == expected
        assert _ask(deephealth, f"{name}.paths") == expected
    assert _ask(deephealth, "q3-results-of-a-prompt-version") == set()
    assert _ask(deephealth, "q5-accepted-result-trail") == set()

    pcqs = {
        path.stem: AUDIT.answers(reasoned, json.loads(path.read_text("utf-8"))["sparql"])
        for path in sorted(PUBLISHED_QUESTIONS.glob("*.json"))
    }
    assert pcqs == {
        "pcq-1-workflows-affected-by-a-tool": {
            (DH_WF, _dh("tools/extract_tissue.cwl")),
            (DH_WF, _dh("tools/classify_tumor.cwl")),
        },
        "pcq-10-kinds-of-an-item": set(),
        "pcq-2-steps-that-change-the-ontology": set(),
        "pcq-3-items-without-a-curator": {(item,) for item in DH_ITEMS},
        "pcq-4-pins-of-deprecated-items": set(),
        "pcq-5-unbound-roles": set(),
        "pcq-6-workflows-reading-an-artifact": set(),
        "pcq-7-tools-that-call-a-model": set(),
        "pcq-9-results-of-withdrawn-items": set(),
    }
