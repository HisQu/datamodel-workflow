"""Manual M3-9-C6 benchmark: fictional rehearsal-sized corpus, no external database.

Run from server: python -m tests.content.impact.benchmark_impact --baseline-ref 776bbba7
The repository and extracted baseline source live in one self-cleaning temp directory.
"""

from __future__ import annotations

# ruff: noqa: T201 - this manual benchmark prints its measurements
import argparse
import asyncio
import gc
import importlib.util
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from dmw.content import build_content_module_from_parts, light_search_adapters
from dmw.content.domain.change_sets import ChangeSetOrigin
from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.data import build_check_engine
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.ids import ProjectId, UserId
from dmw.threads import ThreadsStepCatalogue
from tests.content.conftest import settings_for
from tests.content.corpus.test_corpus_segment_changes import NEW_TEXT, OLD_TEXT, PROVENANCE
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.support import FixedProjectCurators, version_store_provider


async def benchmark(directory: Path, original: bytes | None) -> None:
    settings = settings_for(directory)
    engine = build_check_engine(settings.data.checks)
    engine.start()
    try:
        content = build_content_module_from_parts(
            settings.content,
            data_volume=DataVolume.of(settings.content),
            provider=version_store_provider(settings.content.repositories_root_directory),
            records=InMemoryContentRecords(),
            check_engine=engine,
            step_catalogue=ThreadsStepCatalogue(),
            **light_search_adapters(settings.content.search_index_directory),
            iri_base=settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
            now=lambda: datetime.now(UTC),
        )
        actor, project = UserId.generate(), ProjectId.generate()
        corpus = await content.corpora.create_corpus(
            project_id=project,
            name="Fictional full RG scale",
            actor=actor,
            segmentation=REGISTER_SEGMENTATION,
        )
        initial = tuple(CorpusImportRecord(key=f"entry-{i:06}", text=OLD_TEXT) for i in range(361))
        await content.corpora.import_documents(
            corpus_id=corpus.record.collection_id,
            actor=actor,
            expected_version=None,
            request=CorpusImportRequest(initial, ImportMode.REPLACE_ALL, None),
        )
        records = tuple(
            CorpusImportRecord(
                key=f"entry-{i:06}",
                text=NEW_TEXT
                if i < 265
                else OLD_TEXT
                if i < 361
                else f"Fictional register {i}.\n1. Granted.\n2. Unchanged.",
            )
            for i in range(72_696)
        )
        start = perf_counter()
        proposal = await content.corpus_change_sets.propose_import(
            corpus_id=corpus.record.collection_id,
            actor=actor,
            title="Fictional complete replacement",
            request=CorpusImportRequest(records, ImportMode.REPLACE_ALL, None),
            origin=ChangeSetOrigin(()),
            provenance=PROVENANCE,
        )
        assert proposal is not None
        print(
            f"fixture: 72696 documents; {proposal.counts}; proposal {perf_counter() - start:.3f}s"
        )
        if original is not None:
            path = directory / "baseline_impact.py"
            path.write_bytes(original)
            spec = importlib.util.spec_from_file_location("baseline_impact", path)
            assert spec is not None
            assert spec.loader is not None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            baseline = module.ImpactReportService(
                content.impact._context,  # noqa: SLF001 - compare original service on the same fixture
                content.corpus_change_sets,
            )
            start = perf_counter()
            report = await baseline.report(proposal.record.change_set_id)
            print(
                f"baseline report: {perf_counter() - start:.3f}s; "
                f"{report.documents_changed} changed; {len(report.findings)} findings"
            )
        for iteration in range(3):
            start = perf_counter()
            report = await content.impact.report(proposal.record.change_set_id)
            print(
                f"current report {iteration + 1}: {perf_counter() - start:.3f}s; "
                f"{report.documents_changed} changed; {len(report.findings)} findings"
            )
    finally:
        await engine.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-ref")
    args = parser.parse_args()
    git = shutil.which("git")
    assert git is not None
    original = (
        None
        if args.baseline_ref is None
        else subprocess.run(  # noqa: S603 - fixed read-only Git command and explicit local ref
            [git, "show", f"{args.baseline_ref}:server/src/dmw/content/services/corpus/impact.py"],
            capture_output=True,
            check=True,
        ).stdout
    )
    with TemporaryDirectory(prefix="dmw-demo-impact-benchmark-") as temporary:
        asyncio.run(benchmark(Path(temporary), original))
        gc.collect()  # Release libgit2 handles in cached reader closures before Windows cleanup.
