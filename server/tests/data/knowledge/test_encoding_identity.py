"""Spec: knowledge-data.md K-3/Mapping: immutable results keep their original encoding;
new results alone use changed configuration. Restart with the same fictional records and
an empty store, through the real module-D composition and public read/rebuild services.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.data import CurationDecisionKind, PackageFormat, open_data_module
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.refs import VersionRef
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_lineages import _first

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.mark.parametrize("path", ["graphs", "serialise", "accepted", "rebuild"])
async def test_restart_preserves_encoding_of_old_results(
    tmp_path: Path, path: str, request: pytest.FixtureRequest
) -> None:
    mapping = tmp_path / "mapping.toml"

    def configure(letter: str) -> None:
        mapping.write_text(
            f'mapping_version = "fictional-{letter}@1"\n[terms]\n'
            f'assertion_class = "https://example.invalid/{letter}#Assertion"\n'
            f'source_property = "https://example.invalid/{letter}#source"\n'
            f'fragment_class = "https://example.invalid/{letter}#Fragment"\n',
            encoding="utf-8",
        )

    configure("a")
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=(
            f'[data.knowledge]\nprovenance_mapping_file = "{mapping.as_posix()}"\n'
            '[data.identifiers]\niri_base = "https://example.invalid/a"\n'
        ),
    )
    project = ProjectId.parse(fictional.PROJECT)
    request.addfinalizer(lambda: release_test_database(settings))
    document = VersionRef.parse(fictional.DOCUMENT)
    facts = _first()
    async with (
        open_mongo_database_connection(settings.mongo) as connection,
        open_data_module(
            settings.data, connection, now=lambda: fictional.AT, store_directory=None
        ) as first,
    ):
        knowledge = first.knowledge
        await knowledge.recover()
        original = (await knowledge.extractions.record(facts)).record
        await knowledge.extractions.decide(
            facts.key, kind=CurationDecisionKind.ACCEPT, comment="", curator=UserId.generate()
        )
        graphs = knowledge.extractions.graphs(original)
        package = knowledge.extractions.serialise(original, PackageFormat.N_QUADS)
        assert b"https://example.invalid/a#Assertion" in package
        accepted = await knowledge.accepted_data.accepted_instance_data(project, document)
        names = [
            knowledge.iris.extraction(facts.key),
            knowledge.iris.provenance_graph(facts.key),
        ]
        query = (
            "SELECT ?g ?s ?p ?o WHERE { GRAPH ?g { ?s ?p ?o } "
            f"FILTER (?g IN (<{names[0].value}>, <{names[1].value}>)) }} "
            "ORDER BY ?g ?s ?p ?o"
        )
        stored = await knowledge.queries.select(project, query)

    configure("b")
    changed = settings.data.model_copy(
        update={
            "identifiers": settings.data.identifiers.model_copy(
                update={"iri_base": "https://example.invalid/b"}
            )
        }
    )
    async with (
        open_mongo_database_connection(settings.mongo) as connection,
        open_data_module(
            changed, connection, now=lambda: fictional.AT, store_directory=None
        ) as restarted,
    ):
        knowledge = restarted.knowledge
        await knowledge.recover()
        old = await knowledge.extractions.view(facts.key)
        new = (
            await knowledge.extractions.record(_first().model_copy(update={"output_entry": 21}))
        ).record
        new_bytes = knowledge.extractions.serialise(new, PackageFormat.N_QUADS)
        assert b"https://example.invalid/b#Assertion" in new_bytes
        assert new.digests.mapping_version == "fictional-b@1"
        assert old.digests == original.digests
        if path == "graphs":
            assert knowledge.extractions.graphs(old) == graphs
        elif path == "serialise":
            assert knowledge.extractions.serialise(old, PackageFormat.N_QUADS) == package
        elif path == "accepted":
            assert (
                await knowledge.accepted_data.accepted_instance_data(project, document) == accepted
            )
            for statement in accepted.statements:
                assert (
                    await knowledge.accepted_data.accepted_statement(statement.reference, document)
                    == statement.n_triples
                )
        else:
            assert await knowledge.store.missing_graphs(names) == frozenset(names)
            assert await knowledge.queries.select(project, query) == stored
            assert not await knowledge.store.missing_graphs(names)
