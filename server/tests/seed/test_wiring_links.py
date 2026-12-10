"""Where the process graph keeps a stored text address, it also states the link (F26, F23;
terms from package ontology-relations): a Workflow input fills the input of the placement its
destination names, however deep (`dmwp:fillsInput`); a proposing tool step names the output
it proposes (`dmwp:proposesParameter`); a person step that asks for a choice offers its
options in order (`dmwp:offersOption`). Over the library and processes seeds; fictional."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import RDF, Graph, Literal, URIRef

from dmw.content.process.graph.process_graph import process_graph
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.step_responses import ChoiceResponse
from dmw.content.process.steps import HumanStepDefinition, StepContent
from dmw.content.process.tools import ToolContent
from tests.seed.seed_graphs import IRIS, SEED_GRAPHS, graph_input

if TYPE_CHECKING:
    from dmw.content.process.graph.process_graph import ProcessGraphInput

_P_PLAN_STEP_OF: Final = URIRef("http://purl.org/net/p-plan#isStepOfPlan")
_WFDESC_HAS_OUTPUT: Final = URIRef("http://purl.org/wf4ever/wfdesc#hasOutput")
_POSITION: Final = URIRef("https://schema.org/position")
_NAME: Final = URIRef("https://schema.org/name")
_SEEDS: Final = ("library", "processes")


def _term(name: str) -> URIRef:
    return URIRef(DMWP.term(name).value)


def _seed(name: str) -> tuple[ProcessGraphInput, Graph]:
    layers, pins_library = SEED_GRAPHS[name]
    seed_input = graph_input(*layers, pins_library=pins_library)

    graph = Graph().parse(data=process_graph(seed_input, IRIS), format="turtle")
    return seed_input, graph


@pytest.mark.parametrize("seed", _SEEDS)
def test_each_workflow_input_fills_the_input_its_destination_names(seed: str) -> None:
    _, graph = _seed(seed)
    nested = 0
    destinations = list(graph.subject_objects(_term("destination")))
    assert destinations, "the seed declares Workflow inputs"
    for workflow_input, destination in destinations:
        step_path, _, input_name = str(destination).rpartition(".")
        filled = list(graph.objects(workflow_input, _term("fillsInput")))
        assert len(filled) == 1, (workflow_input, destination)
        placement, _, filled_name = str(filled[0]).rpartition("/inputs/")
        assert filled_name == input_name
        # The placement is a real one, keyed as the destination's last step, in whichever
        # Workflow version places it.
        assert placement.endswith(f"/steps/{step_path.rpartition('.')[2]}")
        assert (URIRef(placement), _P_PLAN_STEP_OF, None) in graph
        workflow = str(workflow_input).rpartition("/inputs/")[0]
        nested += not placement.startswith(f"{workflow}/")
    if seed == "library":
        assert nested > 0, "the library's nested destinations end in their sub-workflows"


@pytest.mark.parametrize("seed", _SEEDS)
def test_a_proposing_tool_step_names_the_output_it_proposes(seed: str) -> None:
    _, graph = _seed(seed)
    proposing = list(graph.subject_objects(_term("proposesOutput")))
    if seed == "library":
        assert proposing, "the library has tool steps that propose content"
    for step, key in proposing:
        output = URIRef(f"{step}/outputs/{key}")
        assert list(graph.objects(step, _term("proposesParameter"))) == [output]
        assert (step, _WFDESC_HAS_OUTPUT, output) in graph, "it is one of the step's outputs"


@pytest.mark.parametrize("seed", _SEEDS)
def test_a_choice_step_offers_its_options_in_order(seed: str) -> None:
    seed_input, graph = _seed(seed)
    choices = 0
    for version in seed_input.versions:
        content = version.content
        if not (
            isinstance(content, StepContent)
            and isinstance(content.definition, HumanStepDefinition)
            and isinstance(content.definition.response, ChoiceResponse)
        ):
            continue
        choices += 1
        step = URIRef(IRIS.item_version(version.reference).value)
        offered = sorted(
            graph.objects(step, _term("offersOption")),
            key=lambda option: int(str(graph.value(option, _POSITION))),
        )
        options = content.definition.response.options
        keys = [str(graph.value(option, _term("key"))) for option in offered]
        assert keys == [option.key for option in options]
        for node, option in zip(offered, options, strict=True):
            assert (node, _NAME, Literal(option.label)) in graph
    if seed == "library":
        assert choices > 0, "the library has person steps that ask for a choice"


@pytest.mark.parametrize("tools_resolve", [True, False], ids=["tools-resolve", "tools-unresolved"])
def test_a_version_held_only_as_a_pin_states_the_same_links(tools_resolve: bool) -> None:  # noqa: FBT001
    # Spec: PG-2: a version a Workflow pins that no tree holds, such as an older step or
    # sub-workflow, is described as its pinners follow it; its links are those of a held
    # version. Its Workflow inputs fill what they fill. A proposed output is a keyed Parameter
    # even where the tool pin does not resolve, since the cardinality shapes compare its key
    # with `dmwp:proposesOutput`.
    seed_input, held = _seed("library")
    pinned = {
        version.reference: (
            None
            if isinstance(version.content, ToolContent) and not tools_resolve
            else version.content
        )
        for version in seed_input.versions
    }
    only_pinned = replace(seed_input, versions=(), pinned_items=pinned)
    graph = Graph().parse(data=process_graph(only_pinned, IRIS), format="turtle")

    fills = _term("fillsInput")
    assert set(graph.subject_objects(fills)) == set(held.subject_objects(fills)) != set()
    proposing = list(graph.subject_objects(_term("proposesOutput")))
    assert proposing, "the library's proposing tool steps are described as pins too"
    for step, key in proposing:
        (output,) = graph.objects(step, _term("proposesParameter"))
        assert (output, RDF.type, _term("Parameter")) in graph
        assert list(graph.objects(output, _term("key"))) == [key]
