"""Spec: the DMW process ontology improves through DMW (Johannes, 9 Dec 01:22-01:26: "it woudl
be the easiest validation for it to do it through itself"; built provisionally, awaiting
acceptance).

One real change walks DMW's own path, in process on a disposable database with fictional
curators: the round-1 review asked that the named values of each controlled-value class be
stated distinct. `owl:AllDifferent` needs a blank node, which the house style forbids, so the
change states `owl:differentFrom` for each pair of values within each class that is
`rdfs:subClassOf skos:Concept`.

a. the installation's administrator seeds the project "DMW process ontology" from the shipped
   file as it was before this change (the file without its folded distinct values); only
   an administrator sees the DMW library the seed pins (F62), so curator-a and curator-b then
   join the project's contributors and curators;
b. an agent's turn reads the controlled values through MCP and proposes the pairs with
   `propose_change_set` (`patch_rdf`); no LLM, the test is the agent;
c. the change set's checks pass: the OWL 2 RL closure without `owl:Nothing`, the development
   shapes and the design competency questions;
d. curator-a alone may not merge it in a team (ADR-0028 D3: a data model change), and the
   refusal says why; curator-b merges;
e. after a version stamp, module B prepares the release as a dry run, with the publish step's
   own dry-run text. Not run: the documentation page (pyLODE runs on a connector, OR-4), the
   person's review step and `make_release` (OR-5), so not the Thread "Release an ontology
   module" itself;
f. DMW's own `patched_source` writes the merged delta into the file's bytes: the result is the
   file plus exactly the change's triples, every other byte kept, and it is the shipped file,
   so the commit that landed the change holds exactly what the walk produced.
"""

from __future__ import annotations

import re
from dataclasses import replace
from functools import partial
from itertools import combinations
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import SystemGroup
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.content.public.project import ReleaseRecord
from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import Iri, Literal, RdfTriple
from dmw.content.term_alignment.upstream_patches import patched_source
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.kernel.released_ontologies import released_ontology
from dmw.seeding import DmwApiClient, process_seed, read_process_seed, seed_processes
from dmw.threads.services.tool_turns.ontology_release_effects import dry_run_text
from tests.api.account_signup import signed_in_invitee
from tests.api.library_extraction import LIBRARY
from tests.api.project_groups import curate_kind, join_project_group, set_merge_rows
from tests.api.routes.threads.test_threads_routes import _started_turn
from tests.api.shipped_library import SHIPPED_LIBRARY_GROUP, shipped_load_outcome
from tests.api.test_dmw_library import _installing, _log_in_headers
from tests.api.threads_setup import (
    SERVER_ORIGIN,
    _ok,
    accept_turn,
    connected_connector,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.seed.agent_threads import agent_thread, agent_workflow, tool_output
from tests.seed.test_dmw_process_ontology_seed import DEVELOPMENT_SEED, DEVELOPMENT_SHAPES_ID
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from tests.api.shipped_library import ShippedLibraryWorld

pytestmark = [
    pytest.mark.mongo_integration,
    pytest.mark.library_install,
    pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP),
]

SYNTAX: Final = OxigraphRdfSyntax()
MAXIMUM_TRIPLES: Final = 100_000
PROCESS: Final = "https://w3id.org/hisqu/dmw/process#"
ONTOLOGY: Final = "https://w3id.org/hisqu/dmw/process"
CONCEPT: Final = "http://www.w3.org/2004/02/skos/core#Concept"
SUBCLASS_OF: Final = Iri("http://www.w3.org/2000/01/rdf-schema#subClassOf")
TYPE: Final = Iri("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
DIFFERENT_FROM: Final = Iri("http://www.w3.org/2002/07/owl#differentFrom")
VERSION_INFO: Final = "http://www.w3.org/2002/07/owl#versionInfo"
VERSION_IRI: Final = "http://www.w3.org/2002/07/owl#versionIRI"
MODULE_ID: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
"""The project's draft of the process ontology (`server/seed/dmw-process-ontology/seed.json`)."""
PUBLICATION_ID: Final = "01a1838a-3cdc-78ca-b16a-a4ece306571d"
CURATOR_A: Final = "curator-a@example.invalid"
CURATOR_B: Final = "curator-b@example.invalid"
DISTINCT_VALUES: Final = re.compile(
    r" ;\r?\n {4}owl:differentFrom dmwp:\w+(?:(?: ,\r?\n {8}| , )dmwp:\w+)*"
)
"""A value's distinct values as DMW's patcher folds them into its first statement: inserted
before the closing `.`, a new predicate at the file's indent, a long object list one value
per line (`upstream_patches._folded`)."""


def test_the_dmw_process_ontology_improves_through_dmw(
    shipped_library_world: ShippedLibraryWorld, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shipped = released_ontology("dmw-process")
    shipped_text = shipped.turtle.decode()
    before_text = DISTINCT_VALUES.sub("", shipped_text)
    before = _graph(before_text)
    wanted = _distinct_value_pairs(before)
    assert len(wanted) >= 70, "the review counted 70 pairs; values were added since, none removed"
    assert not before.triples & wanted
    # (a) The seed loads the file as it was before this change, its bytes otherwise the shipped.
    monkeypatch.setattr(
        process_seed,
        "released_ontology",
        lambda release: (
            replace(shipped, turtle=before_text.encode())
            if release == shipped.release
            else released_ontology(release)
        ),
    )
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=f'[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n',
    )
    try:
        shipped_library_world.installed.copy_into(settings, tmp_path)
        with _installing(settings, tmp_path, LIBRARY) as client:
            _walk(client, before_text, before, wanted, shipped_text)
    finally:
        release_test_database(settings)


def _walk(  # noqa: PLR0915 - one walk, step by step as the module docstring lists them
    client: TestClient,
    before_text: str,
    before: CanonicalGraph,
    wanted: frozenset[RdfTriple],
    shipped_text: str,
) -> None:
    administrator = _log_in_headers(client)
    assert shipped_load_outcome(client, administrator)["state"] == "installed"
    curator_a, curator_a_id = signed_in_invitee(client, administrator, CURATOR_A, "Curator A")
    curator_b, curator_b_id = signed_in_invitee(client, administrator, CURATOR_B, "Curator B")

    # (a) The project, seeded; it holds the file's graph. curator-a joins.
    api = DmwApiClient(TestClientTransport(client))
    project = seed_processes(
        api,
        read_process_seed(DEVELOPMENT_SEED),
        project_name="DMW process ontology",
        user=api.log_in(ADMINISTRATOR_EMAIL, PASSWORD),
    ).project_id
    _join_as_curator(client, administrator, project, curator_a_id)
    seeded = _reference(client, curator_a, project, MODULE_ID)
    assert _module_graph(client, curator_a, seeded) == before

    # The project's own one-step Workflow for an agent that changes its data model: no shipped
    # Workflow takes a problem rather than entries, and the seed binds no agent step.
    for kind in ("prompt", "step", "workflow"):
        curate_kind(client, administrator, project, curator_a_id, kind)
    workflow = agent_workflow(client, curator_a, project)
    _join_as_curator(client, administrator, project, curator_b_id)
    # The project asks for review of data model changes (the default is `allowed` since 14 Dec).
    set_merge_rows(client, administrator, project, "only_when_alone", "data_model")

    # (b) The agent's turn: read the controlled values, propose the pairs.
    world = agent_thread(client, curator_a, project, workflow)
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        accept_turn(connector, start)
        token = str(at(start, "mcp", "token"))
        read = tool_output(
            world,
            token,
            "read_ontology_slice",
            {
                "iris": [CONCEPT],
                "depth": 2,
                "relations": ["subclass_of", "instance_of"],
                "direction": "incoming",
            },
        )
        pairs = _pairs_from_edges(each(read, "edges"))
        assert pairs == wanted, (  # the agent's change is the one the review asked for
            sorted(str(t) for t in pairs ^ wanted)[:5],
            len(pairs),
            len(wanted),
        )
        (module,) = (m for m in each(read, "modules") if at(m, "reference") == seeded)
        output = tool_output(
            world,
            token,
            "propose_change_set",
            {
                "title": "State the controlled values distinct",
                "description": "Round-1 review: each controlled-value class states its "
                "named values pairwise distinct (owl:differentFrom; owl:AllDifferent needs a "
                "blank node).",
                "edits": [
                    {
                        "operation": "patch_rdf",
                        "kind": "ontology_module",
                        "item_id": MODULE_ID,
                        "based_on": str(at(module, "version")),
                        "add_turtle": _turtle(pairs),
                        "remove_turtle": "",
                    }
                ],
            },
        )
    assert at(output, "outcome") == "proposed"
    (item,) = each(output, "items")
    assert (at(item, "added_triples"), at(item, "removed_triples")) == (len(wanted), 0)
    change_set = f"/api/content/change-sets/{at(output, 'change_set_id')}"

    # (c) Its checks ran and pass.
    view = _get(client, curator_b, change_set)
    _assert_checks_pass(view)

    # (d) A data model change in a team: the proposer's own coverage does not count (ADR-0028
    # D3); the other curator's does.
    own = _get(client, curator_a, f"{change_set}/review")
    assert at(own, "summary", "caller_can_merge") is False
    assert at(_get(client, curator_b, f"{change_set}/review"), "summary", "caller_can_merge")
    merge: dict[str, JsonValue] = {"reviewed_head": view["head"], "reason": "As reviewed."}
    refused = client.post(f"{change_set}/merge", json=merge, headers=curator_a)
    assert refused.status_code == 409, refused.text
    assert refused.json()["code"] == "review_approvals_missing"
    assert "a data_model change" in refused.json()["detail"]
    merged = client.post(f"{change_set}/merge", json=merge, headers=curator_b)
    assert merged.status_code == 200, merged.text
    assert at(merged.json(), "review", "change_set", "state") == "merged"
    (diff,) = (i for i in each(view, "items") if str(at(i, "kind")) == "ontology_module")
    base = _module_graph(client, curator_b, str(at(diff, "old")))
    head = _module_graph(client, curator_b, str(at(diff, "new")))
    assert head.triples - base.triples == wanted
    assert not base.triples - head.triples

    # (e) The release, as a dry run, of a stamped version.
    _assert_release_dry_run(client, curator_a, curator_b, project, head)

    # (f) The merged delta, written into the file by DMW's own patcher.
    patched = patched_source(
        before_text,
        base=base,
        head=head,
        syntax=SYNTAX,
        maximum_triples=MAXIMUM_TRIPLES,
        path="server/src/dmw/content/process/graph/dmw-process.ttl",
    )
    assert patched is not None
    assert patched.relaid == (), "no statement of the file was re-laid"
    assert _graph(patched.text).triples == before.triples | wanted
    folds = list(DISTINCT_VALUES.finditer(patched.text))
    assert len(folds) == len({triple.subject for triple in wanted})
    assert DISTINCT_VALUES.sub("", patched.text) == before_text, (
        "only inserted: every byte of the file, comments and layout included, stays"
    )
    assert all(len(line) <= 100 for fold in folds for line in fold.group().splitlines())
    assert patched.text == shipped_text, (
        "the shipped file is exactly what the walk wrote: a new controlled value needs its "
        "distinct values folded into its block, as patched_source places them"
    )


def _distinct_value_pairs(graph: CanonicalGraph) -> frozenset[RdfTriple]:
    """The change the review asked for: within each class of DMW's that is a direct subclass of
    `skos:Concept`, each pair of its named values, in IRI order, stated `owl:differentFrom`."""
    classes = {
        t.subject.value
        for t in graph.triples
        if t.predicate == SUBCLASS_OF
        and t.object == Iri(CONCEPT)
        and isinstance(t.subject, Iri)
        and t.subject.value.startswith(PROCESS)
    }
    members = [
        (t.object.value, t.subject.value)
        for t in graph.triples
        if t.predicate == TYPE
        and isinstance(t.object, Iri)
        and isinstance(t.subject, Iri)
        and t.object.value in classes
        and t.subject.value.startswith(PROCESS)
    ]
    return _pairs(members)


def _pairs_from_edges(edges: list[object]) -> frozenset[RdfTriple]:
    """The same change as the agent builds it from the slice's edges."""
    classes = {
        str(at(e, "source"))
        for e in edges
        if at(e, "relation") == "subclass_of" and at(e, "target") == CONCEPT
    }
    members = [
        (str(at(e, "target")), str(at(e, "source")))
        for e in edges
        if at(e, "relation") == "instance_of" and at(e, "target") in classes
    ]
    return _pairs([(c, v) for c, v in members if c.startswith(PROCESS) and v.startswith(PROCESS)])


def _pairs(members: list[tuple[str, str]]) -> frozenset[RdfTriple]:
    by_class: dict[str, set[str]] = {}
    for owner, value in members:
        by_class.setdefault(owner, set()).add(value)
    return frozenset(
        RdfTriple(Iri(first), DIFFERENT_FROM, Iri(second))
        for values in by_class.values()
        for first, second in combinations(sorted(values), 2)
    )


def _turtle(triples: frozenset[RdfTriple]) -> str:
    """N-Triples lines, which an agent may write as `add_turtle`."""
    lines = (
        f"<{t.subject.value}> <{t.predicate.value}> <{t.object.value}> .\n"
        for t in triples
        if isinstance(t.subject, Iri) and isinstance(t.object, Iri)
    )
    return "".join(sorted(lines))


def _assert_checks_pass(view: dict[str, JsonValue]) -> None:
    checks = view["checks"]
    results = each(checks, "results")
    assert at(checks, "status") == "pass", [
        (at(r, "check_id"), at(r, "status")) for r in results if at(r, "status") != "pass"
    ]
    kinds = [str(at(r, "kind")) for r in results]
    (consistency,) = (r for r in results if at(r, "kind") == "consistency")
    assert at(consistency, "rule_set", "name") == "OWL 2 RL subset"
    assert any(str(at(r, "check_id")).startswith(f"{DEVELOPMENT_SHAPES_ID}@") for r in results)
    questions = len(list((DEVELOPMENT_SEED / "items" / "competency-questions").glob("*.json")))
    assert kinds.count("competency_question") == questions


def _assert_release_dry_run(
    client: TestClient,
    proposer: dict[str, str],
    merger: dict[str, str],
    project: str,
    head: CanonicalGraph,
) -> None:
    """When the ontology is a development pre-release, merge a version stamp first (owl:versionInfo
    without its pre-release suffix, plus owl:versionIRI); then run module B's release dry run."""
    (coming,) = (
        t.object
        for t in head.triples
        if (t.subject, t.predicate) == (Iri(ONTOLOGY), Iri(VERSION_INFO))
    )
    assert isinstance(coming, Literal)
    version = coming.lexical_form.removesuffix("-dev")
    has_version_iri = (
        RdfTriple(Iri(ONTOLOGY), Iri(VERSION_IRI), Iri(f"{ONTOLOGY}/{version}")) in head.triples
    )
    if coming.lexical_form != version or not has_version_iri:
        module = _reference(client, proposer, project, MODULE_ID)
        stamp = _ok(
            client.post(
                f"/api/projects/{project}/content/change-sets",
                headers=proposer,
                json={
                    "title": f"Release {version}",
                    "edits": [
                        {
                            "operation": "patch_rdf",
                            "kind": "ontology_module",
                            "item_id": MODULE_ID,
                            "based_on": module.split("@")[1],
                            "add_turtle": f'<{ONTOLOGY}> <{VERSION_INFO}> "{version}" ;\n'
                            f"    <{VERSION_IRI}> <{ONTOLOGY}/{version}> .\n",
                            "remove_turtle": (
                                f'<{ONTOLOGY}> <{VERSION_INFO}> "{coming.lexical_form}" .\n'
                            ),
                        }
                    ],
                },
            ),
            201,
        )
        merged = client.post(
            f"/api/content/change-sets/{at(stamp, 'change_set', 'change_set_id')}/merge",
            json={"reviewed_head": stamp["head"], "reason": "The release's stamp."},
            headers=merger,
        )
        assert merged.status_code == 200, merged.text
    latest = str(_get(client, merger, f"/api/projects/{project}/content")["latest_version"])
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    prepared = client.portal.call(
        partial(
            resources.content.ontology_releases.prepare,
            version=CollectionVersionRef.parse(latest),
            module=VersionRef.parse(_reference(client, merger, project, MODULE_ID)),
            target=VersionRef.parse(_reference(client, merger, project, PUBLICATION_ID)),
            documentation=b"",  # pyLODE's page needs a connector (OR-4): not rendered here
            record=ReleaseRecord(thread_id="the self-walk test, no Thread", model_version=latest),
        )
    )
    assert prepared.target.dry_run
    assert prepared.header.version == version
    assert prepared.branch == f"dmw-release/process-{version}"
    (base,) = (f.content for f in prepared.files if f.path.endswith(f"{version}-base.ttl"))
    distinct = {t for t in head.triples if t.predicate == DIFFERENT_FROM}
    assert distinct <= _graph(base.decode()).triples
    # The project holds two shapes items; the release publishes their union as one file.
    (shapes,) = (f.content for f in prepared.files if f.path.endswith(f"{version}-shapes.ttl"))
    assert "# The union of these shapes items:" in shapes.decode()
    assert "# - DMW ontology quality shapes" in shapes.decode()
    assert f"public/dmw/process/{version}.ttl" in dry_run_text(prepared)
    # F36: beside the ontology, what a reuser needs: the library's process shapes and
    # questions, the project's example graphs, a catalogue and a README.
    bundle = f"public/dmw/process/{version}"
    paths = {f.path for f in prepared.files}
    assert {
        f"{bundle}/process-shapes.ttl",
        f"{bundle}/catalog-v001.xml",
        f"{bundle}/README.md",
        f"{bundle}/examples/a-workflow-as-dmw-writes-it.ttl",
    } <= paths
    assert any(path.startswith(f"{bundle}/queries/") for path in paths)
    (process_shapes,) = (
        f.content for f in prepared.files if f.path == f"{bundle}/process-shapes.ttl"
    )
    assert "# - DMW process ontology cardinalities" in process_shapes.decode()
    (catalogue,) = (f.content for f in prepared.files if f.path == f"{bundle}/catalog-v001.xml")
    assert f'uri="../core/{version}.ttl"' in catalogue.decode()


def _join_as_curator(
    client: TestClient, administrator: dict[str, str], project: str, user_id: str
) -> None:
    """A contributor, who views and proposes, in the starter group that curates every kind."""
    for group in (SystemGroup.CONTRIBUTORS, SystemGroup.CURATORS):
        join_project_group(client, administrator, project, group, user_id)


def _module_graph(client: TestClient, headers: dict[str, str], reference: str) -> CanonicalGraph:
    opened = _get(client, headers, f"/api/content/items/{reference}")
    return _graph(str(at(opened, "rdf", "turtle")))


def _graph(text: str) -> CanonicalGraph:
    """As the import reads a module: line endings made LF."""
    lf = text.replace("\r\n", "\n")
    parsed = SYNTAX.parse_turtle(lf.encode(), maximum_triples=MAXIMUM_TRIPLES)
    return canonical_graph(parsed.triples, SYNTAX)


def _reference(client: TestClient, headers: dict[str, str], project: str, item_id: str) -> str:
    """The item's version reference at the project's latest model version."""
    found = _get(client, headers, f"/api/projects/{project}/content/items/by-id/{item_id}")
    return str(found["reference"])


def _get(client: TestClient, headers: dict[str, str], path: str) -> dict[str, JsonValue]:
    return _ok(client.get(path, headers=headers))
