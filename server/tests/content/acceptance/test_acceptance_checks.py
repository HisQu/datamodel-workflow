"""Spec: E3 (workflow design proposal section 9, 0.4 step 10; WI-8.2, WI-8.3; loop L-B),
with R6 and R8 of 0.8. Before a result is accepted, module D runs module B's check of its
instance data, the one its submission passed: the terms, then the reasoning on the closure
of the asked profile, then the shapes. A logical inconsistency blocks, whoever made the
result. So does a contradiction between the parts of one vita, checked together, and an
interpretive claim. Without the reasoning nothing passes: it reads `cannot_run`. Module B's
real checker and module D's real engine; fictional data model and people only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.release_sources import ContentReleaseSources
from dmw.content.public.project import CreateItem, OntologyModuleContent, ShapesContent
from dmw.data import (
    CurationDecisionKind,
    InstanceDataFacts,
    RecordedEvidence,
    RecordedStatement,
)
from dmw.kernel.checks import ClaimKind, InferenceMode, ReasoningProfile
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.rdf_vocabularies import RDF_TYPE
from tests.data.knowledge import fictional_facts as fictional
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.data import ExtractionFacts, KnowledgeData, ResultKey
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

EX: Final = FICTIONAL_NAMESPACE
CURATOR: Final = UserId.generate()
MODEL: Final = OntologyModuleContent(
    kind="ontology_module",
    name="Fictional register model",
    turtle=PREFIXES
    + """
ex:Person a owl:Class ; rdfs:label "Person"@en .
ex:Monk a owl:Class ; rdfs:label "Monk"@en ; rdfs:subClassOf ex:Person .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en ; owl:disjointWith ex:Person .
ex:livesIn a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Monastery .
ex:name a owl:DatatypeProperty ; rdfs:domain ex:Person .
""",
)
NAMES_REQUIRED: Final = ShapesContent(
    kind="shapes",
    name="Persons have names",
    turtle=PREFIXES
    + """
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path ex:name ; sh:minCount 1 ; sh:message "A person needs a name." ] .
""",
    inference=InferenceMode.NONE,
)
_TYPE: Final = f"<{RDF_TYPE.value}>"


def _entity(name: str) -> str:
    return f"<urn:dmw:entity:{name}>"


def _typed(name: str, cls: str) -> str:
    return f"{_entity(name)} {_TYPE} <{EX}{cls}> ."


def _named(name: str) -> str:
    return f'{_entity(name)} <{EX}name> "{name.title()}" .'


class _World:
    def __init__(self, content: ContentModule, knowledge: KnowledgeData) -> None:
        self.content = content
        self.knowledge = knowledge
        self.project = ProjectId.generate()

    def attach(self) -> _World:
        self.knowledge.release_sources.attach(ContentReleaseSources(self.content))
        return self

    async def model(self, *items: OntologyModuleContent | ShapesContent) -> CollectionVersionRef:
        view = await self.content.project_change_sets.propose_change_set(
            project_id=self.project,
            title="Fictional data model",
            edits=[CreateItem(item) for item in items or (MODEL, NAMES_REQUIRED)],
            actor=CURATOR,
            admit_pins=admit_any_pins,
        )
        await self.content.change_sets.merge_change_set(
            view.record.change_set_id, reviewed_head=view.diff.head, actor=CURATOR, reason="Ok."
        )
        return await self.content.project_content.latest_version(self.project)

    async def result(
        self,
        model: CollectionVersionRef,
        entry: int,
        *triples: str,
        facts: ExtractionFacts | None = None,
        claim: ClaimKind = ClaimKind.EXPLICIT,
    ) -> ResultKey:
        """Instance data recorded as it is, never through a submission's checks: a result
        recorded before them, or carried forward, is not checked again until it is
        accepted."""
        base = facts or fictional.agent_facts(output_entry=entry)
        made = base.model_copy(
            update={
                "project_id": str(self.project),
                "label_list": None,
                "annotations": (),
                "labels": (),
                "instance_data": InstanceDataFacts(
                    model=str(model),
                    statements=(
                        RecordedStatement(
                            triples=triples,
                            evidence=(
                                RecordedEvidence(
                                    segment=f"{fictional.DOCUMENT}#entry.1",
                                    start=0,
                                    end=3,
                                    quote="Ada",
                                ),
                            ),
                            note="",
                            claim=claim,
                        ),
                    ),
                ),
            }
        )
        await self.knowledge.extractions.record(made)
        return made.key


@dataclass(frozen=True, slots=True)
class _Refusal:
    """The details of an `acceptance_blocked_by_checks` refusal."""

    status: str
    extractions: list[str]
    problems: list[dict[str, JsonValue]]


async def _refusal(
    knowledge: KnowledgeData,
    *sources: ResultKey,
    reasoning_profile: ReasoningProfile | None = None,
) -> _Refusal:
    with pytest.raises(DmwError) as refused:
        await knowledge.extractions.require_checks_pass(
            sources, reasoning_profile=reasoning_profile
        )
    assert refused.value.code is ErrorCode.ACCEPTANCE_BLOCKED_BY_CHECKS, refused.value
    details = refused.value.details
    status, extractions, problems = (
        details.get("status"),
        details.get("extractions"),
        details.get("problems"),
    )
    assert isinstance(status, str), details
    assert isinstance(extractions, list), details
    assert isinstance(problems, list), details
    return _Refusal(
        status=status,
        extractions=[key for key in extractions if isinstance(key, str)],
        problems=[problem for problem in problems if isinstance(problem, dict)],
    )


async def test_an_interpretive_claim_is_blocked_and_an_unresolved_one_passes(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """R6 (WI-9.4): extraction asserts only what the passage states. An interpretive
    statement was recorded and shown; it is never accepted. An unresolved one is."""
    world = _World(content_module, knowledge).attach()
    model = await world.model()
    triples = (_typed("ada", "Person"), _named("ada"))
    interpretive = await world.result(model, 7, *triples, claim=ClaimKind.INTERPRETIVE)
    unresolved = await world.result(model, 9, *triples, claim=ClaimKind.UNRESOLVED)

    refused = await _refusal(knowledge, interpretive)

    assert refused.status == "fail"
    assert [problem["index"] for problem in refused.problems] == [0]
    assert "interpretive" in str(refused.problems)
    await knowledge.extractions.require_checks_pass([unresolved])


async def test_a_profile_no_engine_here_reasons_in_cannot_run(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """R8: the profile is an input; OWL 2 DL is not available today, so the result cannot
    be accepted on it, never accepted on OWL 2 RL's closure instead."""
    world = _World(content_module, knowledge).attach()
    source = await world.result(await world.model(), 7, _typed("bert", "Person"), _named("bert"))

    refused = await _refusal(knowledge, source, reasoning_profile=ReasoningProfile.OWL_2_DL)

    assert refused.status == "cannot_run"
    assert "OWL 2 DL" in str(refused.problems)
    await knowledge.extractions.require_checks_pass(
        [source], reasoning_profile=ReasoningProfile.OWL_2_RL
    )


async def test_an_inconsistent_unit_is_blocked_and_a_consistent_one_passes(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """A named person who is also a monastery: the shapes hold, the closure does not."""
    world = _World(content_module, knowledge).attach()
    model = await world.model()
    inconsistent = await world.result(
        model, 7, _typed("ada", "Person"), _typed("ada", "Monastery"), _named("ada")
    )
    consistent = await world.result(model, 9, _typed("bert", "Person"), _named("bert"))

    refused = await _refusal(knowledge, inconsistent)

    assert refused.status == "fail"
    assert refused.extractions == [str(inconsistent)]
    assert any(
        "Contradiction" in str(problem) and "disjoint" in str(problem)
        for problem in refused.problems
    ), refused
    await knowledge.extractions.require_checks_pass([consistent])


async def test_a_persons_result_passes_the_same_gate(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """A person's corrected result is checked like an agent's (human-checks, E3)."""
    world = _World(content_module, knowledge).attach()
    model = await world.model()
    edited = await world.result(
        model,
        11,
        _typed("ada", "Monk"),
        f"{_entity('ada')} <{EX}livesIn> {_entity('ada')} .",
        _named("ada"),
        facts=fictional.human_facts(reviewed_entry=7, output_entry=11),
    )

    refused = await _refusal(knowledge, edited)

    assert any("Contradiction" in str(problem) for problem in refused.problems)


async def test_parts_consistent_alone_are_blocked_together(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """Two parts of one vita: each holds alone; together the range of `livesIn` makes the
    monk a monastery too. Checked together, as an assembled vita is, they are blocked."""
    world = _World(content_module, knowledge).attach()
    model = await world.model()
    first = await world.result(model, 7, _typed("ada", "Monk"), _named("ada"))
    second = await world.result(
        model, 9, f"{_entity('fabel')} <{EX}livesIn> {_entity('ada')} .", _named("fabel")
    )
    for part in (first, second):
        await knowledge.extractions.require_checks_pass([part])

    refused = await _refusal(knowledge, first, second)

    assert refused.extractions == [str(first), str(second)]
    assert any("Contradiction" in str(problem) for problem in refused.problems)


async def test_a_terms_problem_names_its_result_and_statement(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    world = _World(content_module, knowledge).attach()
    model = await world.model()
    fine = await world.result(model, 7, _typed("ada", "Person"), _named("ada"))
    invented = await world.result(model, 9, f'{_entity("bert")} <{EX}invented> "x" .')

    refused = await _refusal(knowledge, fine, invented)

    assert refused.status == "fail"
    assert {
        "extraction": str(invented),
        "index": 0,
        "reason": f"<{EX}invented> is no property of the bound data model.",
    } in refused.problems


async def test_without_a_checker_nothing_is_accepted(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """No module B attached: nothing can reason, so the result cannot be accepted."""
    world = _World(content_module, knowledge)
    model = await world.model()
    source = await world.result(model, 7, _typed("bert", "Person"), _named("bert"))

    refused = await _refusal(knowledge, source)

    assert refused.status == "cannot_run"


async def test_results_against_different_model_versions_are_not_checked_together(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    world = _World(content_module, knowledge).attach()
    first = await world.result(await world.model(), 7, _typed("ada", "Person"), _named("ada"))
    newer = await world.model(
        OntologyModuleContent(
            kind="ontology_module",
            name="Fictional extra",
            turtle=PREFIXES + 'ex:Abbey a owl:Class ; rdfs:label "Abbey"@en .\n',
        )
    )
    second = await world.result(newer, 9, _typed("bert", "Person"), _named("bert"))

    with pytest.raises(DmwError) as refused:
        await knowledge.extractions.require_checks_pass([first, second])

    assert refused.value.code is ErrorCode.INVALID_VALUE


async def test_annotations_have_nothing_to_check(knowledge: KnowledgeData) -> None:
    facts = fictional.agent_facts(output_entry=7)
    await knowledge.extractions.record(facts)

    await knowledge.extractions.require_checks_pass([facts.key])


async def test_an_answer_that_decided_already_is_not_checked_again(
    content_module: ContentModule, knowledge: KnowledgeData
) -> None:
    """A repeat of an accept answer after a stop settles as it did, even if its checks
    would not pass now; any other answer is checked."""
    world = _World(content_module, knowledge).attach()
    model = await world.model()
    source = await world.result(
        model, 7, _typed("ada", "Person"), _typed("ada", "Monastery"), _named("ada")
    )
    await knowledge.extractions.decide(
        source,
        kind=CurationDecisionKind.ACCEPT,
        comment="",
        curator=CURATOR,
        answer_key="run:answer",
    )

    await knowledge.extractions.require_checks_pass([source], answer_key="run:answer")
    with pytest.raises(DmwError) as refused:
        await knowledge.extractions.require_checks_pass([source], answer_key="run:other")
    assert refused.value.code is ErrorCode.ACCEPTANCE_BLOCKED_BY_CHECKS
