"""Fictional fixtures with known answers, by construction.

Each one states what a correct OWL 2 RL reading and a correct OWL 2 DL reading make of it.
The RL answers are what DMW's engine must give (its tests hold it to them); the DL answers
are what a DL reasoner must add. Nothing here comes from a real project.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

NS: Final = "http://example.invalid/ab#"
_PREFIXES: Final = f"""@prefix : <{NS}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""


@dataclass(frozen=True, slots=True)
class Fixture:
    fixture_id: str
    description: str
    turtle: str
    rl_consistent: bool
    dl_consistent: bool
    rl_unsatisfiable: frozenset[str]
    dl_unsatisfiable: frozenset[str]
    """Every unsatisfiable class a DL reasoner finds: the RL ones and the rest."""


def _iris(*names: str) -> frozenset[str]:
    return frozenset(f"{NS}{name}" for name in names)


def _fixture(
    fixture_id: str,
    description: str,
    body: str,
    *,
    rl_consistent: bool = True,
    dl_consistent: bool | None = None,
    rl_unsatisfiable: tuple[str, ...] = (),
    dl_unsatisfiable: tuple[str, ...] | None = None,
) -> Fixture:
    return Fixture(
        fixture_id=fixture_id,
        description=description,
        turtle=_PREFIXES + body,
        rl_consistent=rl_consistent,
        dl_consistent=rl_consistent if dl_consistent is None else dl_consistent,
        rl_unsatisfiable=_iris(*rl_unsatisfiable),
        dl_unsatisfiable=_iris(
            *(rl_unsatisfiable if dl_unsatisfiable is None else dl_unsatisfiable)
        ),
    )


_DISJOINT_CLASSES: Final = ":A a owl:Class . :B a owl:Class . :A owl:disjointWith :B .\n"
_UNSATISFIABLE_EXISTENTIAL: Final = """:A a owl:Class . :B a owl:Class . :A owl:disjointWith :B .
:p a owl:ObjectProperty .
:C a owl:Class ;
    rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :p ; owl:someValuesFrom :A ] ,
                    [ a owl:Restriction ; owl:onProperty :p ; owl:allValuesFrom :B ] .
"""


def _chain(length: int, individuals: int) -> str:
    """A subclass chain `C0 <- C1 <- ... ` and individuals typed at the bottom: the OWL 2 RL
    closure grows with the square of `length` and with `individuals * length`."""
    lines = [f":C{n} a owl:Class ." for n in range(length)]
    lines += [f":C{n} rdfs:subClassOf :C{n - 1} ." for n in range(1, length)]
    lines += [f":i{n} a :C{length - 1} ." for n in range(individuals)]
    return "\n".join(lines) + "\n"


FIXTURES: Final = (
    _fixture(
        "ok-small",
        "A consistent taxonomy with one instance.",
        ":A a owl:Class . :B a owl:Class ; rdfs:subClassOf :A . :x a :B .\n",
    ),
    _fixture(
        "rl-cax-dw",
        "An individual of two disjoint classes (cax-dw).",
        _DISJOINT_CLASSES + ":x a :A , :B .\n",
        rl_consistent=False,
    ),
    _fixture(
        "rl-cax-adc",
        "An individual of two members of an AllDisjointClasses axiom (cax-adc).",
        ":A a owl:Class . :B a owl:Class . :C a owl:Class .\n"
        "[ a owl:AllDisjointClasses ; owl:members ( :A :B :C ) ] .\n:x a :A , :C .\n",
        rl_consistent=False,
    ),
    _fixture(
        "rl-cls-nothing2",
        "An individual of owl:Nothing (cls-nothing2).",
        ":x a owl:Nothing .\n",
        rl_consistent=False,
    ),
    _fixture(
        "rl-cls-com",
        "An individual of a class and of its complement (cls-com).",
        ":A a owl:Class . :B a owl:Class ; owl:complementOf :A .\n:x a :A , :B .\n",
        rl_consistent=False,
    ),
    _fixture(
        "rl-prp-irp",
        "An irreflexive property related to itself (prp-irp).",
        ":p a owl:ObjectProperty , owl:IrreflexiveProperty .\n:x :p :x .\n",
        rl_consistent=False,
    ),
    _fixture(
        "rl-prp-asyp",
        "An asymmetric property related both ways (prp-asyp).",
        ":p a owl:ObjectProperty , owl:AsymmetricProperty .\n:x :p :y . :y :p :x .\n",
        rl_consistent=False,
    ),
    _fixture(
        "rl-prp-pdw",
        "Two disjoint properties between the same pair (prp-pdw).",
        ":p a owl:ObjectProperty . :q a owl:ObjectProperty . :p owl:propertyDisjointWith :q .\n"
        ":x :p :y . :x :q :y .\n",
        rl_consistent=False,
    ),
    _fixture(
        "rl-eq-diff1",
        "Two individuals both the same and different (eq-diff1).",
        ":x owl:sameAs :y . :x owl:differentFrom :y .\n",
        rl_consistent=False,
    ),
    _fixture(
        "rl-inferred-clash",
        "A clash only the closure shows: the type comes from a domain axiom.",
        _DISJOINT_CLASSES + ":p rdfs:domain :B .\n:x a :A ; :p :y .\n",
        rl_consistent=False,
    ),
    _fixture(
        "rl-unsat-two-superclasses",
        "A class below two disjoint classes.",
        _DISJOINT_CLASSES + ":C a owl:Class ; rdfs:subClassOf :A , :B .\n",
        rl_unsatisfiable=("C",),
    ),
    _fixture(
        "rl-unsat-intersection",
        "A class equivalent to the intersection of two disjoint classes (scm-int).",
        _DISJOINT_CLASSES
        + ":C a owl:Class ; owl:equivalentClass [ a owl:Class ; owl:intersectionOf ( :A :B ) ] .\n",
        rl_unsatisfiable=("C",),
    ),
    _fixture(
        "dl-unsat-union",
        "A class below a union whose parts are both disjoint with it: only a disjunction shows it.",
        ":A a owl:Class . :B a owl:Class . :C a owl:Class ; owl:disjointWith :A , :B ;\n"
        "    rdfs:subClassOf [ a owl:Class ; owl:unionOf ( :A :B ) ] .\n",
        dl_unsatisfiable=("C",),
    ),
    _fixture(
        "dl-unsat-existential",
        "A class that needs a p-value in A and allows only p-values in B, which are disjoint.",
        _UNSATISFIABLE_EXISTENTIAL,
        dl_unsatisfiable=("C",),
    ),
    _fixture(
        "dl-unsat-cardinality",
        "A class that needs two p-values and allows at most one.",
        ":p a owl:ObjectProperty .\n:C a owl:Class ;\n"
        "    rdfs:subClassOf [ a owl:Restriction ; owl:onProperty :p ; owl:minCardinality 2 ] ,\n"
        "                    [ a owl:Restriction ; owl:onProperty :p ; owl:maxCardinality 1 ] .\n",
        dl_unsatisfiable=("C",),
    ),
    _fixture(
        "dl-inconsistent-instance",
        "An individual of a DL-unsatisfiable class: inconsistent in DL, no clash in RL.",
        _UNSATISFIABLE_EXISTENTIAL + ":x a :C .\n",
        dl_consistent=False,
        dl_unsatisfiable=("C",),
    ),
    _fixture(
        "closure-chain-100",
        "A 100-class subclass chain with 200 individuals at the bottom: the closure's size.",
        _chain(100, 200),
    ),
    _fixture(
        "closure-chain-250",
        "A 250-class subclass chain with 400 individuals at the bottom: the closure's size.",
        _chain(250, 400),
    ),
)


def fixture_by_id(fixture_id: str) -> Fixture:
    for fixture in FIXTURES:
        if fixture.fixture_id == fixture_id:
            return fixture
    message = f"No fixture {fixture_id!r}."
    raise KeyError(message)
