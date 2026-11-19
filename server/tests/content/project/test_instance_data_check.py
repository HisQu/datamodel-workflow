"""The gate of instance data (knowledge-data.md K-9): the statements use only the bound
model's terms and name their individuals `entity:<local>`. Then the reasoning finds no
contradiction on the OWL 2 RL closure, and the model's shapes pass, in that order, before
anything is recorded (E3, WI-8.2, WI-8.3). Fictional model only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import CreateItem, OntologyModuleContent, ShapesContent
from dmw.kernel.checks import CheckKind, InferenceMode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.services.change_sets.instance_data import CheckedInstanceData

EX: Final = FICTIONAL_NAMESPACE
MODEL: Final = (
    PREFIXES
    + """
ex:Person a owl:Class ; rdfs:label "Person"@en .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en ; owl:disjointWith ex:Person .
ex:Monk a owl:Class ; rdfs:label "Monk"@en ; rdfs:subClassOf ex:Person .
ex:livesIn a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Monastery .
ex:name a owl:DatatypeProperty ; rdfs:domain ex:Person .
"""
)
SHAPES: Final = (
    PREFIXES
    + """
ex:PersonShape a sh:NodeShape ;
    sh:targetClass ex:Person ;
    sh:property [ sh:path ex:name ; sh:minCount 1 ; sh:message "A person needs a name." ] .
"""
)
PREFIX_LINES: Final = (
    f"@prefix ex: <{EX}> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
)

pytestmark = pytest.mark.asyncio


async def _model(
    content_module: ContentModule, shapes_names: tuple[str, ...] = ("Persons have names",)
) -> CollectionVersionRef:
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add the fictional model",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=MODEL)),
            *(
                CreateItem(
                    ShapesContent(
                        kind="shapes", name=name, turtle=SHAPES, inference=InferenceMode.NONE
                    )
                )
                for name in shapes_names
            ),
        ],
        actor=UserId.generate(),
        admit_pins=admit_any_pins,
    )
    return CollectionVersionRef(collection_id=view.record.collection_id, commit=view.diff.head)


async def _check(
    content_module: ContentModule, *statements: str
) -> tuple[tuple[tuple[str, ...], ...], list[str]]:
    version = await _model(content_module)
    checked = await content_module.instance_data.check(
        version, prefixes=PREFIX_LINES, statements=statements
    )
    return checked.statements, [problem.reason for problem in checked.problems]


async def test_individuals_of_the_models_terms_pass_the_gate(
    content_module: ContentModule,
) -> None:
    statements, problems = await _check(
        content_module,
        'entity:ada a ex:Person ; ex:name "Ada" .',
        "entity:ada ex:livesIn entity:fictiabbey . entity:fictiabbey a ex:Monastery .",
    )

    assert problems == []
    assert len(statements[0]) == 2  # canonical N-Triples lines, sorted
    assert all(line.endswith(" .") for line in statements[1])
    assert "<urn:dmw:entity:fictiabbey>" in "".join(statements[1])


async def test_the_shapes_gate_a_person_without_a_name(content_module: ContentModule) -> None:
    _, problems = await _check(content_module, "entity:nameless a ex:Person .")

    assert any("A person needs a name." in problem for problem in problems)


async def test_the_shapes_check_the_closure_whatever_their_item_says(
    content_module: ContentModule,
) -> None:
    """WI-8.2, R8: SHACL runs on the reasoning's closure. Ortwin lives somewhere, so the
    domain of `livesIn` makes him a person, and he has no name. The shapes item reads the
    data as written (`inference: none`), yet the check of instance data finds him."""
    _, problems = await _check(
        content_module,
        "entity:ortwin ex:livesIn entity:sonstwo . entity:sonstwo a ex:Monastery .",
    )

    assert any("A person needs a name." in problem for problem in problems), problems


async def test_the_reasoning_refuses_a_contradiction_no_shape_catches(
    content_module: ContentModule,
) -> None:
    """A person who is also a monastery, with a name: the shapes hold, the closure does not
    (WI-8.3: a logical inconsistency blocks)."""
    _, problems = await _check(
        content_module, 'entity:ada a ex:Person , ex:Monastery ; ex:name "Ada" .'
    )

    assert any("Contradiction" in problem and "disjoint" in problem for problem in problems), (
        problems
    )


async def test_the_reasoning_runs_first_then_the_shapes(content_module: ContentModule) -> None:
    """WI-8.2: reasoning first, then SHACL; the report says so in its order."""
    version = await _model(content_module)

    checked = await content_module.instance_data.check(
        version, prefixes=PREFIX_LINES, statements=['entity:ada a ex:Person ; ex:name "Ada" .']
    )

    assert checked.problems == ()
    assert checked.report is not None
    kinds = [result.kind for result in checked.report.results]
    assert kinds[0] is CheckKind.CONSISTENCY, kinds
    assert kinds.index(CheckKind.CONSISTENCY) < kinds.index(CheckKind.SHAPES), kinds


async def test_parts_consistent_alone_are_refused_together(content_module: ContentModule) -> None:
    """Two parts of one vita: each holds on its own. Together the range of `livesIn` makes
    the monk a monastery too. The check of their union refuses it, as an assembled vita's
    check must (E3: a cross-part inconsistent assembly is blocked)."""
    version = await _model(content_module)
    first = 'entity:ada a ex:Monk ; ex:name "Ada" .'
    second = 'entity:fabel ex:livesIn entity:ada ; ex:name "Fabel" .'

    def reasons(checked: CheckedInstanceData) -> list[str]:
        return [problem.reason for problem in checked.problems]

    for part in (first, second):
        alone = await content_module.instance_data.check(
            version, prefixes=PREFIX_LINES, statements=[part]
        )
        assert reasons(alone) == [], part

    together = await content_module.instance_data.check(
        version, prefixes=PREFIX_LINES, statements=[first, second]
    )

    assert any("Contradiction" in reason for reason in reasons(together)), reasons(together)


@pytest.mark.parametrize(
    ("statement", "reason"),
    [
        ("_:b a ex:Person .", "Blank nodes are not allowed"),
        ("ex:Person a ex:Monastery .", "not an individual of this extraction"),
        ('entity:x ex:invented "y" .', "no property of the bound data model"),
        ("entity:x a ex:Invented .", "no class of the bound data model"),
        ("entity:x a owl:Class .", "no class of the bound data model"),
        ("entity:x ex:livesIn rdfs:Class .", "W3C vocabulary"),
        ("entity:x a ex:Person", "The Turtle is invalid"),
    ],
)
async def test_extraction_may_not_declare_or_invent_model_terms(
    content_module: ContentModule, statement: str, reason: str
) -> None:
    _, problems = await _check(content_module, statement)

    assert any(reason in problem for problem in problems), problems


async def test_refused_statements_beyond_the_listed_problems_are_still_counted(
    content_module: ContentModule,
) -> None:
    """The check lists its first problems and counts them all, so a reader told "50 listed"
    is told how many there are (#216 cut 2, Sol round 1)."""
    version = await _model(content_module)
    statements = [f"<{EX}person{number}> a ex:Person ." for number in range(60)]

    checked = await content_module.instance_data.check(
        version, prefixes=PREFIX_LINES, statements=statements
    )

    assert len(checked.problems) == 50
    assert checked.problems_found == 60


async def test_violations_beyond_the_engines_listing_are_still_counted(
    content_module: ContentModule,
) -> None:
    """The engine lists at most `maximum_findings_per_check` findings of a check (100 by
    default) and counts every violation; the admission's count includes those it did not
    list (#216 cut 2, Sol round 2)."""
    version = await _model(content_module)
    nameless = " ".join(f"entity:person{number} a ex:Person ." for number in range(101))

    checked = await content_module.instance_data.check(
        version, prefixes=PREFIX_LINES, statements=[nameless]
    )

    assert checked.problems_found == 101


async def test_a_violation_two_shapes_report_is_listed_once_and_counted_as_the_engine_counts(
    content_module: ContentModule,
) -> None:
    """Violations count as the engine counts them, every occurrence, listed or not, so the
    total never depends on where its listing stops; the list names each problem once (#216
    cut 2, Sol round 3)."""
    version = await _model(content_module, ("Persons have names", "Persons are named"))

    checked = await content_module.instance_data.check(
        version, prefixes=PREFIX_LINES, statements=["entity:nameless a ex:Person ."]
    )

    assert len(checked.problems) == 1
    assert checked.problems_found == 2
