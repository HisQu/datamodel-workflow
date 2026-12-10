"""Accepted results as nanopublications (K-5; investigation option (a)): one valid, trusty
nanopublication per accepted member with statements, an index whose members are exactly the
release's, the same bytes on every export, supersession only toward an accepted
predecessor the export issued, and no package byte or result digest changed. All data is
fictional."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.data import (
    CurationDecision,
    CurationDecisionKind,
    DatasetId,
    DatasetMember,
    DatasetVersion,
    PackageFormat,
)
from dmw.data.knowledge.domain.values import CurationDecisionId
from dmw.data.knowledge.graphs.nanopublications import (
    MAXIMUM_INDEX_ENTRIES,
    index_nanopublications,
)
from dmw.data.knowledge.graphs.packages import package_quads
from dmw.data.knowledge.graphs.trusty_uris import ARTIFACT_CODE, PLACEHOLDER, artifact_code
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Iri, Literal, Quad, canonical_n_quads
from dmw.kernel.rdf_vocabularies import NP, NPX, PROV, RDF_TYPE
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.golden_release import (
    PACKAGE_SHA256,
    RESULT_GRAPHS_SHA256,
    golden_release,
)
from tests.data.knowledge.nanopublication_world import (
    DATASET,
    IRIS,
    World,
    check_nanopublication,
)

if TYPE_CHECKING:
    from dmw.data import ExtractionRecord
    from dmw.data.knowledge.services.publications import NanopublicationExport

CHECKED_BY_NANOPUB_RS: Final = Path(__file__).parent / "golden/nanopublication.trig"
"""A fictional nanopublication that nanopub-rs 0.2.0 (`np check`, Python binding
`nanopub-sign`) accepted as "valid: 1 trusty without signature" on 10 Dec 2026."""


def test_each_accepted_member_is_one_valid_nanopublication_and_the_index_is_the_release() -> None:
    world = World()
    members = [world.result(fictional.agent_facts(output_entry=n), accepted=True) for n in (7, 9)]
    version = world.release(*members)

    export = _export(world, version)
    units = _nanopublications(export.content)
    for nanopublication, quads in units.items():
        check_nanopublication(quads, nanopublication)
    roots = [n for n, quads in units.items() if _has(quads, None, RDF_TYPE, NPX["NanopubIndex"])]
    assert len(roots) == 1
    elements = {q.object for q in units[roots[0]] if q.predicate == NPX["includesElement"]}
    assert elements == set(units) - set(roots)
    # Each element links back to its original result: exactly the release's members.
    originals = {
        q.object
        for n in elements
        for q in units[_iri(n)]
        if q.predicate == PROV["wasDerivedFrom"] and q.subject == _iri(n).child("assertion")
    }
    assert originals == {IRIS.extraction(record.facts.key) for record in members}
    assert (export.issued, export.left_out_without_statements) == (2, 0)


def test_a_second_export_of_the_same_release_gives_the_same_bytes() -> None:
    world = World()
    first = world.release(world.result(fictional.agent_facts(), accepted=True))
    once = _export(world, first).content
    world.release(world.result(fictional.agent_facts(output_entry=9), accepted=True))
    assert _export(world, first).content == once
    assert hashlib.sha256(once).hexdigest() == _export(world, first).digest.removeprefix("sha256:")


def test_the_export_changes_no_package_byte_result_digest_or_record() -> None:
    golden = golden_release()
    world = World()
    record = world.result(golden.facts, accepted=True)
    stored = record.model_dump_json()
    version = world.release(record)
    _export(world, version)
    graphs = golden.graphs
    assert hashlib.sha256(
        canonical_n_quads([*graphs.assertion, *graphs.provenance])
    ).hexdigest() == (RESULT_GRAPHS_SHA256)
    package = canonical_n_quads(package_quads(golden.release, [golden.facts]))
    assert hashlib.sha256(package).hexdigest() == PACKAGE_SHA256
    assert world.records[str(golden.facts.key)].model_dump_json() == stored


def test_a_correction_supersedes_the_accepted_predecessor_the_export_issued() -> None:
    world = World()
    original = world.result(fictional.agent_facts(output_entry=7), accepted=True)
    first = world.release(original)
    # An unaccepted proposal in between is passed over; the accepted correction revises it.
    world.result(fictional.human_facts(reviewed_entry=7, output_entry=11), accepted=False)
    correction = world.result(
        fictional.human_facts(reviewed_entry=11, output_entry=15), accepted=True
    )
    second = world.release(correction)

    issued_first = _nanopublications(_export(world, first).content)
    original_unit = _unit_of(issued_first, original)
    issued_second = _nanopublications(_export(world, second).content)
    correction_unit = _unit_of(issued_second, correction)
    information = correction_unit.child("pubinfo")
    assert {
        q.object
        for q in issued_second[correction_unit]
        if q.predicate == NPX["supersedes"] and q.graph == information
    } == {original_unit}
    assert original_unit not in issued_second


def test_an_unaccepted_correction_cannot_supersede_an_accepted_publication() -> None:
    world = World()
    original = world.result(fictional.agent_facts(output_entry=7), accepted=True)
    proposal = world.result(fictional.human_facts(reviewed_entry=7), accepted=False)
    first = world.release(original)
    units = _nanopublications(_export(world, first).content)
    assert not any(q.predicate == NPX["supersedes"] for quads in units.values() for q in quads)
    # A release cannot issue the proposal: with a refusal frozen where its acceptance belongs,
    # the export refuses rather than infer an approval from its generation.
    refusal = CurationDecision(
        decision_id=str(CurationDecisionId.generate()),
        extraction=str(proposal.facts.key),
        kind=CurationDecisionKind.REJECT,
        curator=fictional.REVIEWER,
        comment="Not this one.",
        at=fictional.AT,
    )
    member = DatasetMember(
        extraction=str(proposal.facts.key),
        assertion_digest=proposal.digests.assertion,
        provenance_digest=proposal.digests.provenance,
        accepted_by=refusal.decision_id,
    )
    forged = first.release.model_copy(
        update={"number": 2, "members": (member,), "decisions": (refusal,)}
    )
    world.versions.append(
        DatasetVersion(release=forged, package_digest="sha256:" + "0" * 64, package_quads=0)
    )
    with pytest.raises(DmwError) as raised:
        _export(world, world.versions[-1])
    assert raised.value.code is ErrorCode.STORED_DATA_INVALID


def test_an_accepted_result_without_statements_is_left_out_and_counted() -> None:
    world = World()
    full = world.result(fictional.agent_facts(output_entry=7), accepted=True)
    empty = world.result(
        fictional.agent_facts(output_entry=9).model_copy(update={"annotations": ()}),
        accepted=True,
    )
    export = _export(world, world.release(full, empty))
    assert (export.issued, export.left_out_without_statements) == (1, 1)
    with pytest.raises(DmwError) as raised:
        _export(world, world.release(empty))
    assert raised.value.code is ErrorCode.DATASET_MEMBER_INVALID


def test_above_the_member_limit_the_root_lists_subindexes_that_together_hold_the_members() -> None:
    world = World()
    version = world.release(world.result(fictional.agent_facts(), accepted=True))
    members = [
        IRIS.at(f"nanopubs/RA{index:043d}") for index in range(2 * MAXIMUM_INDEX_ENTRIES + 1)
    ]
    *subindexes, root = index_nanopublications(version.release, members)
    assert {q.object for q in root.quads if q.predicate == NPX["includesSubindex"]} == {
        index.iri for index in subindexes
    }
    listed = [
        q.object
        for index in subindexes
        for q in index.quads
        if q.predicate == NPX["includesElement"]
    ]
    assert sorted(listed, key=str) == sorted(members, key=str)
    for index in (*subindexes, root):
        entries = [
            q
            for q in index.quads
            if q.predicate in {NPX["includesElement"], NPX["includesSubindex"]}
        ]
        assert len(entries) <= MAXIMUM_INDEX_ENTRIES
        check_nanopublication(list(index.quads), index.iri)


def test_the_catalogue_lists_the_export_with_its_own_checksum() -> None:
    world = World()
    version = world.release(world.result(fictional.agent_facts(), accepted=True))
    export = _export(world, version)
    store = pyoxigraph.Store()
    catalogue = asyncio.run(
        world.publications().catalogue(DatasetId.parse(DATASET), PackageFormat.N_QUADS)
    )
    store.load(catalogue, format=pyoxigraph.RdfFormat.N_QUADS)
    solutions = store.query(
        "PREFIX dcat: <http://www.w3.org/ns/dcat#> PREFIX spdx: <http://spdx.org/rdf/terms#> "
        "PREFIX dct: <http://purl.org/dc/terms/> SELECT ?value ?root WHERE { "
        "?d dcat:mediaType <http://www.iana.org/assignments/media-types/application/trig> ; "
        "spdx:checksum/spdx:checksumValue ?value ; dct:hasPart ?root }",
        use_default_graph_as_union=True,
    )
    assert isinstance(solutions, pyoxigraph.QuerySolutions)
    rows = [(str(row[0].value), str(row[1].value)) for row in solutions]
    assert rows == [(export.digest.removeprefix("sha256:"), export.root_index.value)]


def test_the_trusty_uri_agrees_with_nanopub_rs_on_a_checked_nanopublication() -> None:
    quads = _quads(CHECKED_BY_NANOPUB_RS.read_bytes())
    [nanopublication] = {
        q.subject for q in quads if q.predicate == RDF_TYPE and q.object == NP["Nanopublication"]
    }
    code = ARTIFACT_CODE.search(nanopublication.value)
    assert code is not None
    check_nanopublication(quads, nanopublication)
    replaced = [
        Quad(
            Iri(q.subject.value.replace(code.group(), PLACEHOLDER)),
            q.predicate,
            Iri(q.object.value.replace(code.group(), PLACEHOLDER))
            if isinstance(q.object, Iri)
            else q.object,
            Iri(q.graph.value.replace(code.group(), PLACEHOLDER)),
        )
        for q in quads
    ]
    assert artifact_code(replaced) == code.group()


def _export(world: World, version: DatasetVersion) -> NanopublicationExport:
    return asyncio.run(world.publications().nanopublications(version))


def _nanopublications(trig: bytes) -> dict[Iri, list[Quad]]:
    """Each nanopublication of a file with its quads, by the graphs named below it."""
    quads = _quads(trig)
    units = {
        q.subject for q in quads if q.predicate == RDF_TYPE and q.object == NP["Nanopublication"]
    }
    return {
        unit: [q for q in quads if q.graph.value.startswith(f"{unit.value}/")] for unit in units
    }


def _unit_of(units: dict[Iri, list[Quad]], record: ExtractionRecord) -> Iri:
    result = IRIS.extraction(record.facts.key)
    [unit] = [
        unit
        for unit, quads in units.items()
        if _has(quads, unit.child("assertion"), PROV["wasDerivedFrom"], result)
    ]
    return unit


def _has(quads: list[Quad], subject: Iri | None, predicate: Iri, value: Iri) -> bool:
    return any(
        (subject is None or q.subject == subject) and q.predicate == predicate and q.object == value
        for q in quads
    )


def _quads(trig: bytes) -> list[Quad]:
    found = []
    for quad in pyoxigraph.parse(trig, format=pyoxigraph.RdfFormat.TRIG):
        obj = quad.object
        if isinstance(obj, pyoxigraph.NamedNode):
            value: Iri | Literal = Iri(obj.value)
        else:
            assert isinstance(obj, pyoxigraph.Literal)
            datatype = obj.datatype.value
            plain = obj.language is not None or datatype.endswith("#string")
            value = Literal(obj.value, None if plain else Iri(datatype), obj.language)
        assert isinstance(quad.subject, pyoxigraph.NamedNode)
        assert isinstance(quad.graph_name, pyoxigraph.NamedNode)
        found.append(
            Quad(
                Iri(quad.subject.value),
                Iri(quad.predicate.value),
                value,
                Iri(quad.graph_name.value),
            )
        )
    return found


def _iri(term: object) -> Iri:
    assert isinstance(term, Iri)
    return term
