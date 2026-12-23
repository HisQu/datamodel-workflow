"""Corpus imports below the data volume's floor (accounts.md SU-1; Johannes, 15 Dec
2026: "if ... the file system is low we can have fail safes to not overflow the server")."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.change_sets import ChangeSetOrigin
from dmw.content.public.corpus import (
    CorpusImportProvenance,
    CorpusImportRequest,
    ImportMode,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.content.conftest import settings_for
from tests.content.fictional_corpora import FLAT_RECORDS, FLAT_SEGMENTATION
from tests.support import FREE_DISK_FLOOR_VARIABLE

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.kernel.config import DmwSettings


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> DmwSettings:
    """No disk has this much free: the installation is below its floor."""
    monkeypatch.setenv(FREE_DISK_FLOOR_VARIABLE, str(1 << 62))
    return settings_for(tmp_path)


@pytest.mark.asyncio
async def test_below_the_floor_a_corpus_import_is_refused_and_writes_no_version(
    content_module: ContentModule,
) -> None:
    # Spec: accounts.md SU-1: below the floor, people's corpus imports are refused with
    # `storage_low`, administrators' too (module B decides no roles; imports are the bytes
    # that fill the disk), and nothing is written.
    corpus = await content_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Fictional register",
        segmentation=FLAT_SEGMENTATION,
        actor=UserId.generate(),
    )
    request = CorpusImportRequest(
        records=FLAT_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
    )

    with pytest.raises(DmwError) as imported:
        await content_module.corpora.import_documents(
            corpus_id=corpus.record.collection_id,
            request=request,
            expected_version=None,
            actor=UserId.generate(),
        )

    assert imported.value.code is ErrorCode.STORAGE_LOW
    overview = await content_module.corpora.corpus_overview(corpus.record.collection_id)
    assert overview.latest_version == corpus.latest_version


@pytest.mark.asyncio
async def test_below_the_floor_a_runs_result_is_proposed_and_a_persons_own_file_is_not(
    content_module: ContentModule,
) -> None:
    # Spec: accounts.md SU-1: a running Run's own results still go through below the
    # floor, so the Run finishes; a person's own file is refused.
    corpus = await content_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Fictional register",
        segmentation=FLAT_SEGMENTATION,
        actor=UserId.generate(),
    )
    request = CorpusImportRequest(
        records=FLAT_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
    )
    change_sets = content_module.corpus_change_sets

    with pytest.raises(DmwError) as own_file:
        await change_sets.propose_import(
            corpus_id=corpus.record.collection_id,
            request=request,
            title="A person's own file",
            actor=UserId.generate(),
            origin=ChangeSetOrigin(()),
            provenance=None,
        )
    from_run = await change_sets.propose_import(
        corpus_id=corpus.record.collection_id,
        request=request,
        title="A fictional tool's result",
        actor=UserId.generate(),
        origin=ChangeSetOrigin(()),
        provenance=CorpusImportProvenance(
            tool="fictional-tool",
            runtime="fictional-runtime",
            environment_digest=None,
            source_files=(),
            import_sha256="sha256:" + "1" * 64,
            mode=ImportMode.REPLACE_ALL,
        ),
    )

    assert own_file.value.code is ErrorCode.STORAGE_LOW
    assert from_run is not None
