"""NRESE's contracts as DMW's NRESE engine calls them (ADR-0049 point 1), one test per contract,
against a real server of the pinned OWL-RS commit; fictional data only.

Opt-in: DMW_TEST_NRESE_ROOT names a disposable server's root URL (`http://127.0.0.1:<port>`, auth
off). The spec lines cite OWL-RS `docs/ops/http-api.md` at the pinned commit ("http-api").
A test that fails here is an observation for `docs/nrese-observations.md`, never a fix in DMW.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Final
from uuid import uuid4

import pyoxigraph
import pytest

from dmw.data.nrese.client import (
    N_TRIPLES,
    SPARQL_RESULTS_JSON,
    DatasetScope,
    NreseClient,
    NreseReasoning,
    NreseRefusal,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

# Capture before the autouse environment-isolation fixture clears DMW_*.
ROOT: Final = os.environ.get("DMW_TEST_NRESE_ROOT")
SECONDS: Final = 30.0
EX: Final = "http://example.org/fictional/"
TYPE: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
SUBCLASS: Final = "<http://www.w3.org/2000/01/rdf-schema#subClassOf>"
EVERYTHING: Final = "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }"


@pytest.fixture
def client() -> NreseClient:
    if not ROOT:
        pytest.skip("Set DMW_TEST_NRESE_ROOT to a disposable NRESE server of the pinned commit")
    return NreseClient(ROOT, token=None, response_limit_bytes=16 * 1024 * 1024)


def _repository(client: NreseClient, reasoning: NreseReasoning) -> Iterator[str]:
    name = f"dmw-contract-{uuid4().hex}"
    client.create_repository(name, reasoning, query_timeout_ms=30_000, seconds=SECONDS)
    yield name
    client.delete_repository(name, SECONDS)


@pytest.fixture
def reasoner(client: NreseClient) -> Iterator[str]:
    """A fresh `owl2-rl` repository, deleted after the test."""
    yield from _repository(client, NreseReasoning.OWL_2_RL)


@pytest.fixture
def store(client: NreseClient) -> Iterator[str]:
    """A fresh repository without reasoning, deleted after the test."""
    yield from _repository(client, NreseReasoning.DISABLED)


def ex(name: str) -> str:
    return f"<{EX}{name}>"


def put(
    client: NreseClient,
    repository: str,
    *lines: str,
    graph: str | None = None,
    replace: bool = False,
    preserve_labels: bool = False,
) -> None:
    target = "" if graph is None else f" <{graph}>"
    payload = "".join(f"{line}{target} .\n" for line in lines).encode()
    client.send_statements(
        repository, payload, replace=replace, seconds=SECONDS, preserve_labels=preserve_labels
    )


def construct(client: NreseClient, repository: str, scope: DatasetScope) -> set[str]:
    body = client.query(repository, EVERYTHING, scope, accept=N_TRIPLES, seconds=SECONDS)
    return {str(quad.triple) for quad in pyoxigraph.parse(body, pyoxigraph.RdfFormat.N_TRIPLES)}


def select(client: NreseClient, repository: str, query: str, scope: DatasetScope) -> list[str]:
    body = client.query(repository, query, scope, accept=SPARQL_RESULTS_JSON, seconds=SECONDS)
    answer = pyoxigraph.parse_query_results(body, pyoxigraph.QueryResultsFormat.JSON)
    assert isinstance(answer, pyoxigraph.QuerySolutions)
    return [str(solution[0]) for solution in answer]


def test_readiness_and_build(client: NreseClient) -> None:
    """Spec: http-api "Service and operations": `/readyz` answers `ready` with 200 on a started
    server; `/version` names the build (`service`, `version`)."""
    assert client.ready(SECONDS)
    build = client.build(SECONDS)
    assert build.service
    assert build.version


def test_repository_lifecycle(client: NreseClient) -> None:
    """Spec: http-api "Engine API": `PUT /api/v1/repositories/{id}` creates (201), a second
    `PUT` is 409, `DELETE` removes it; a removed repository answers 404."""
    name = f"dmw-contract-{uuid4().hex}"
    client.create_repository(name, NreseReasoning.DISABLED, query_timeout_ms=1_000, seconds=SECONDS)
    with pytest.raises(NreseRefusal) as second:
        client.create_repository(
            name, NreseReasoning.DISABLED, query_timeout_ms=1_000, seconds=SECONDS
        )
    assert second.value.status == 409
    client.delete_repository(name, SECONDS)
    with pytest.raises(NreseRefusal) as gone:
        client.query(name, EVERYTHING, DatasetScope(infer=False), accept=N_TRIPLES, seconds=SECONDS)
    assert gone.value.status == 404


def test_one_payload_shares_its_blank_nodes_and_answers_keep_their_labels(
    client: NreseClient, store: str
) -> None:
    """Spec: http-api "RDF4J" `POST …/statements` with N-Quads puts each quad in the graph it
    names, one payload's blank node one node across its graphs; and (the engine relies on it)
    a node's label is the same in every later answer, N-Triples and results JSON alike."""
    payload = f"_:x {ex('p')} {ex('one')} <{EX}g1> .\n_:x {ex('p')} {ex('two')} <{EX}g2> .\n"
    client.send_statements(store, payload.encode(), replace=False, seconds=SECONDS)
    both = construct(
        client, store, DatasetScope(infer=False, default_graphs=(f"{EX}g1", f"{EX}g2"))
    )
    (label,) = {triple.split(" ")[0] for triple in both}
    query = f"SELECT ?x WHERE {{ ?x {ex('p')} {ex('two')} }}"
    assert select(client, store, query, DatasetScope(infer=False, default_graphs=(f"{EX}g2",))) == [
        label
    ]


def test_each_payload_gets_fresh_blank_node_labels_even_when_asked_to_keep_them(
    client: NreseClient, store: str
) -> None:
    """A known gap, not a contract: at the pin, NRESE gives every payload fresh blank nodes,
    `preserveNodeId` notwithstanding (OWL-RS `rdf4j.rs`: read only for a transaction's
    removals). One label in two payloads names two nodes, neither printed as sent. The NRESE
    engine translates labels because of it and is not selectable (import contract
    `nrese-engine-not-selectable`). This test fails the day NRESE keeps the labels (announced
    for v1.5.2): then the engine sends them kept and the translation and that contract go."""
    label = f"_:dmw{uuid4().hex}"
    put(client, store, f"{label} {ex('p')} {ex('one')}", graph=f"{EX}g1", preserve_labels=True)
    put(client, store, f"{label} {ex('p')} {ex('two')}", graph=f"{EX}g2", preserve_labels=True)
    both = construct(
        client, store, DatasetScope(infer=False, default_graphs=(f"{EX}g1", f"{EX}g2"))
    )
    subjects = {triple.split(" ")[0] for triple in both}
    assert len(subjects) == 2
    assert label not in subjects


def test_removing_a_graph_leaves_the_others_and_size_counts_one(
    client: NreseClient, store: str
) -> None:
    """Spec: http-api "RDF4J": `DELETE …/statements` with a `context` removes that graph's
    statements only; `GET …/size` with a `context` counts one graph's statements."""
    put(
        client,
        store,
        f"{ex('a')} {ex('p')} {ex('one')}",
        f"{ex('b')} {ex('p')} {ex('one')}",
        graph=f"{EX}g1",
    )
    put(client, store, f"{ex('a')} {ex('p')} {ex('kept')}", graph=f"{EX}g2")
    assert client.size(store, f"{EX}g1", SECONDS) == 2
    client.remove_graph(store, f"{EX}g1", SECONDS)
    assert client.size(store, f"{EX}g1", SECONDS) == 0
    assert client.size(store, f"{EX}g2", SECONDS) == 1


def test_infer_switches_the_rl_inferences(client: NreseClient, reasoner: str) -> None:
    """Spec: http-api "Queries": `infer=false` reads the asserted statements, `infer=true` adds the
    repository's OWL 2 RL inferences (cax-sco: a member of a subclass is a member of the class)."""
    put(
        client,
        reasoner,
        f"{ex('Cat')} {SUBCLASS} {ex('Animal')}",
        f"{ex('felix')} {TYPE} {ex('Cat')}",
    )
    inferred = f"{ex('felix')} {TYPE} {ex('Animal')}"
    assert inferred not in construct(client, reasoner, DatasetScope(infer=False))
    assert inferred in construct(client, reasoner, DatasetScope(infer=True))


def test_property_chain_is_entailed(client: NreseClient, reasoner: str) -> None:
    """Spec: OWL 2 RL prp-spo2, which an `owl2-rl` repository reasons by (http-api "Engine API",
    `reasoning` by mode name); DMW's embedded engine adds it as a rule, NRESE must not need that."""
    rdf = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
    put(
        client,
        reasoner,
        f"{ex('hasGrandparent')} <http://www.w3.org/2002/07/owl#propertyChainAxiom> _:l1",
        f"_:l1 <{rdf}first> {ex('hasParent')}",
        f"_:l1 <{rdf}rest> _:l2",
        f"_:l2 <{rdf}first> {ex('hasParent')}",
        f"_:l2 <{rdf}rest> <{rdf}nil>",
        f"{ex('anna')} {ex('hasParent')} {ex('bert')}",
        f"{ex('bert')} {ex('hasParent')} {ex('carla')}",
    )
    assert f"{ex('anna')} {ex('hasGrandparent')} {ex('carla')}" in construct(
        client, reasoner, DatasetScope(infer=True)
    )


def test_a_put_without_graph_replaces_what_is_reasoned_on(
    client: NreseClient, reasoner: str
) -> None:
    """Spec: http-api "RDF4J" `PUT …/statements` without a `context` replaces every statement; the
    inferences of the replaced statements go with them (one commit, rematerialised)."""
    put(
        client,
        reasoner,
        f"{ex('Cat')} {SUBCLASS} {ex('Animal')}",
        f"{ex('felix')} {TYPE} {ex('Cat')}",
    )
    put(
        client,
        reasoner,
        f"{ex('Dog')} {SUBCLASS} {ex('Animal')}",
        f"{ex('rex')} {TYPE} {ex('Dog')}",
        replace=True,
    )
    closure = construct(client, reasoner, DatasetScope(infer=True))
    assert f"{ex('rex')} {TYPE} {ex('Animal')}" in closure
    assert not any(ex("felix") in triple for triple in closure)


def test_dataset_parameters_choose_the_graphs(client: NreseClient, store: str) -> None:
    """Spec: SPARQL 1.1 Protocol §2.1.4, as http-api "Queries" serves it: `default-graph-uri`
    makes a named graph the query's default graph, `named-graph-uri` makes a graph readable by
    `GRAPH`; a graph not named is not read."""
    put(client, store, f"{ex('a')} {ex('p')} {ex('one')}", graph=f"{EX}g1")
    put(client, store, f"{ex('a')} {ex('p')} {ex('two')}", graph=f"{EX}g2")
    only_g1 = construct(client, store, DatasetScope(infer=False, default_graphs=(f"{EX}g1",)))
    assert only_g1 == {f"{ex('a')} {ex('p')} {ex('one')}"}
    query = f"SELECT ?o WHERE {{ GRAPH <{EX}g2> {{ ?s ?p ?o }} }}"
    scope = DatasetScope(infer=False, default_graphs=(f"{EX}g1",), named_graphs=(f"{EX}g2",))
    assert select(client, store, query, scope) == [ex("two")]


def test_one_accept_header_serves_every_query_form(client: NreseClient, store: str) -> None:
    """Spec: http-api "Formats": the server picks the format by the query form among those
    `Accept` lists: results JSON for SELECT and ASK, N-Triples for CONSTRUCT."""
    put(client, store, f"{ex('a')} {ex('p')} {ex('b')}", graph=f"{EX}g")
    accept = f"{N_TRIPLES}, {SPARQL_RESULTS_JSON}"
    scope = DatasetScope(infer=False, default_graphs=(f"{EX}g",))
    ask = client.query(store, "ASK { ?s ?p ?o }", scope, accept=accept, seconds=SECONDS)
    assert ask.lstrip()[:1] == b"{"
    triples = client.query(store, EVERYTHING, scope, accept=accept, seconds=SECONDS)
    assert triples.decode().strip() == f"{ex('a')} {ex('p')} {ex('b')} ."


def test_syntax_error_is_a_bad_request(client: NreseClient, store: str) -> None:
    """Spec: http-api "Example: a SPARQL syntax error": 400 with problem type `bad-request`."""
    with pytest.raises(NreseRefusal) as refusal:
        client.query(
            store,
            "SELECT ?x WHERE { ?x a }",
            DatasetScope(infer=False),
            accept=SPARQL_RESULTS_JSON,
            seconds=SECONDS,
        )
    assert (refusal.value.status, refusal.value.problem) == (400, "bad-request")


def test_inconsistent_statements_are_refused_with_their_rule(
    client: NreseClient, reasoner: str
) -> None:
    """Spec: http-api "Example: a commit refused as inconsistent": an `owl2-rl` repository refuses
    a write that makes the data inconsistent, 400 `reasoner-reject` naming the rule (cax-dw), and
    commits nothing. Until G-24 offers holding it, DMW's NRESE engine cannot reason on such a
    graph."""
    owl = "http://www.w3.org/2002/07/owl#"
    with pytest.raises(NreseRefusal) as refusal:
        put(
            client,
            reasoner,
            f"{ex('Cat')} <{owl}disjointWith> {ex('Dog')}",
            f"{ex('felix')} {TYPE} {ex('Cat')}",
            f"{ex('felix')} {TYPE} {ex('Dog')}",
        )
    assert (refusal.value.status, refusal.value.problem, refusal.value.rule) == (
        400,
        "reasoner-reject",
        "cax-dw",
    )
    assert construct(client, reasoner, DatasetScope(infer=False)) == set()


OWL: Final = "http://www.w3.org/2002/07/owl#"
DISJOINT_BELOW: Final = (
    f"{ex('Cat')} {TYPE} <{OWL}Class>",
    f"{ex('Dog')} {TYPE} <{OWL}Class>",
    f"{ex('CatDog')} {TYPE} <{OWL}Class>",
    f"{ex('Cat')} <{OWL}disjointWith> {ex('Dog')}",
    f"{ex('CatDog')} {SUBCLASS} {ex('Cat')}",
    f"{ex('CatDog')} {SUBCLASS} {ex('Dog')}",
)


def test_classification_lists_unsatisfiable_classes_of_a_consistent_ontology(
    client: NreseClient, store: str
) -> None:
    """Spec: http-api "Classification": the OWL 2 DL classification of what the repository
    asserts, also without reasoning; `consistent` true, `unsatisfiable` the classes that can have
    no instance, `complete` when nothing was left out."""
    put(client, store, *DISJOINT_BELOW)
    answer = client.classification(store, SECONDS)
    assert (answer.consistent, answer.complete, answer.unsatisfiable) == (
        True,
        True,
        [f"{EX}CatDog"],
    )


def test_classification_decides_an_inconsistent_ontology(client: NreseClient, store: str) -> None:
    """Spec: http-api "Classification": `consistent` false when the ontology has no model, and
    then nothing is listed."""
    put(client, store, *DISJOINT_BELOW, f"{ex('felix')} {TYPE} {ex('CatDog')}")
    answer = client.classification(store, SECONDS)
    assert (answer.consistent, answer.unsatisfiable) == (False, [])


def test_classification_leaves_a_datatype_outside_the_owl_2_map_undecided(
    client: NreseClient, store: str
) -> None:
    """Spec: http-api "Classification": `consistent` null where the consistency is not decided,
    `complete` false, and `incomplete` says why (here: a literal's datatype outside the OWL 2
    datatype map). DMW reports that as undecided, never as a pass."""
    put(
        client,
        store,
        f"{ex('p')} {TYPE} <{OWL}DatatypeProperty>",
        f'{ex("a")} {ex("p")} "1"^^{ex("customType")}',
    )
    answer = client.classification(store, SECONDS)
    assert (answer.consistent, answer.complete) == (None, False)
    assert any(f"{EX}customType" in reason for reason in answer.incomplete)
