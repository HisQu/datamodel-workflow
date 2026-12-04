"""A data model version's readiness for the task its reviewed examples state (I-216; ADR-0045):
the service that reads its inputs and composes the verdict by the rules of
`readiness_cases.py`. Everything it reads at a version is exact (the commit, its pins, the
document versions its examples quote), so a verdict is kept in memory for its version once
computed; one with a case that could not run, or a source not settled, is computed again,
as the check results are (`check_result_cache.py`).
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import FewShotExampleVersion
from dmw.content.project.check_requests import version_checks_at
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.project_repository import read_item_version
from dmw.content.services.change_sets.readiness_cases import (
    DataModelReadiness,
    ReadinessCase,
    ReadinessCaseKind,
    readiness_cases,
    readiness_verdict,
    rehearsal_case,
)
from dmw.content.services.change_sets.shape_term_references import unresolved_shape_terms
from dmw.content.services.context import in_worker_thread
from dmw.kernel.bounded_cache import BoundedCache
from dmw.kernel.checks import CheckStatus
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SEGMENT_SEPARATOR, SegmentRef, VersionRef

if TYPE_CHECKING:
    from dmw.content.domain.documents import CorpusDocument
    from dmw.content.project.check_requests import VersionChecks
    from dmw.content.project.item_contents import FewShotExampleContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.services.change_sets.instance_data import (
        CheckedInstanceData,
        InstanceDataService,
    )
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.content.services.project.ontology import OntologyService
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.checks import CheckReport, TestDataCheck
    from dmw.kernel.refs import CollectionVersionRef

MAXIMUM_KEPT_VERDICTS: Final = 64


class QuoteAnchoring(Protocol):
    """Whether a quote lies in a passage, by the rule the evidence of submitted instance data
    is anchored with (module C's, W-6), injected so B imports nothing of C."""

    def refusal(self, document: CorpusDocument, passage: SegmentRef, quote: str) -> str | None:
        """Why `quote` cannot be anchored in `passage` of `document`; `None` if it can."""
        ...


@final
class DataModelReadinessService:
    __slots__ = (
        "_context",
        "_corpora",
        "_instance_data",
        "_ontology",
        "_quote_anchoring",
        "_verdicts",
    )

    def __init__(
        self,
        context: ContentContext,
        ontology: OntologyService,
        instance_data: InstanceDataService,
        corpora: CorpusService,
        quote_anchoring: QuoteAnchoring | None,
    ) -> None:
        """`quote_anchoring` is `None` in compositions without module C: no rehearsal runs."""
        self._context = context
        self._ontology = ontology
        self._instance_data = instance_data
        self._corpora = corpora
        self._quote_anchoring = quote_anchoring
        self._verdicts: BoundedCache[CollectionVersionRef, DataModelReadiness] = BoundedCache(
            MAXIMUM_KEPT_VERDICTS
        )

    async def readiness(
        self, version: CollectionVersionRef, report: CheckReport
    ) -> DataModelReadiness:
        """The version's readiness from `report`, the model's check report at `version` the
        caller already holds, and one admission of each positive example's output with the
        questions asked over it, which the result cache answers again."""
        kept = self._verdicts.get(version)
        if kept is not None:
            return kept
        context = self._context

        def read() -> tuple[VersionChecks, dict[str, FewShotExampleContent | None]]:
            store = context.open_store(version.collection_id)
            checks = version_checks_at(store, version.commit)
            return checks, {
                example.check_id: _example_content(store, example.check_id, context.item_files)
                for example in checks.test_data
                if not example.expected_violations
            }

        checks, examples = await in_worker_thread(read)
        asked = {
            check_id: tuple(
                replace(question, test_data=None)
                for question in checks.question_checks[CheckedGraph.MODEL]
                if question.test_data == check_id
            )
            for check_id in examples
        }
        positives = [example for example in checks.test_data if example.check_id in examples]
        admissions = {
            example.check_id: await self._instance_data.check(
                version,
                prefixes="",
                statements=(example.data.turtle.decode(),),
                questions=asked[example.check_id],
            )
            for example in positives
        }
        rehearsals: dict[str, ReadinessCase] = {}
        settled = True
        for example in positives:
            check_id = example.check_id
            evidence, resolved = await self._evidence(
                version, example, examples[check_id], admissions[check_id]
            )
            settled = settled and resolved
            control = (
                await self._instance_data.answers_without_data(version, asked[check_id])
                if evidence.status is CheckStatus.PASSED and asked[check_id]
                else None
            )
            rehearsals[check_id] = rehearsal_case(
                evidence, admissions[check_id], control, asked[check_id]
            )
        model = await self._ontology.model_graph(version)
        kinds = {iri: term.kind for iri, term in model.terms.items()}
        syntax = context.item_files.rdf.syntax
        limit = context.item_files.rdf.limits.maximum_item_triples
        shape_terms = await in_worker_thread(
            lambda: {
                shapes.check_id: unresolved_shape_terms(
                    syntax.parse_turtle(shapes.shapes.turtle, maximum_triples=limit).triples,
                    kinds,
                )
                for shapes in checks.shapes_checks[CheckedGraph.MODEL]
            }
        )
        cases = readiness_cases(
            checks,
            {result.check_id: result for result in report.results},
            admissions,
            shape_terms,
            rehearsals,
        )
        status, summary = readiness_verdict(cases)
        readiness = DataModelReadiness(version=version, status=status, summary=summary, cases=cases)
        if settled and all(case.status is not CheckStatus.CANNOT_RUN for case in cases):
            self._verdicts.put(version, readiness)
        return readiness

    async def _evidence(
        self,
        version: CollectionVersionRef,
        example: TestDataCheck,
        content: FewShotExampleContent | None,
        admission: CheckedInstanceData,
    ) -> tuple[ReadinessCase, bool]:
        """Whether the example's input, as the quote, is found in the passage its source
        names, as a submission's evidence must be (D2); not exercised where its output is
        not admitted, it names no passage, no module anchors quotes here, or the passage is
        outside this project's corpora. With it, whether the outcome is settled: a source
        that is not in this project's corpora (yet) or cannot be read now is read again."""

        def case(status: CheckStatus, summary: str) -> ReadinessCase:
            return ReadinessCase(
                ReadinessCaseKind.EVIDENCE_REHEARSAL,
                example.check_id,
                example.title,
                status,
                summary,
            )

        anchoring = self._quote_anchoring
        reason = _unexercised(admission, content, anchors=anchoring is not None)
        if reason is not None or anchoring is None or content is None or content.source is None:
            return case(CheckStatus.NOT_CHECKED, f"Not tested: {reason}"), True
        passage = SegmentRef.parse(content.source)
        if not await self._in_own_corpora(version, passage.document):
            return case(
                CheckStatus.NOT_CHECKED,
                "Not tested: its source is not in this project's corpora. Import its document, "
                "or name a passage of one the project holds.",
            ), False
        try:
            document = (await self._corpora.open_document(passage.document)).document
        except DmwError as error:
            if error.code not in {ErrorCode.RESOURCE_NOT_FOUND, ErrorCode.CONTENT_STORE_FAILED}:
                raise
            return case(CheckStatus.CANNOT_RUN, f"Evidence: {error.message}"), False
        refusal = anchoring.refusal(document, passage, content.input_text)
        if refusal is not None:
            return case(CheckStatus.FAILED, f"Evidence: {refusal}"), True
        return case(CheckStatus.PASSED, "Its quote is found in its passage."), True

    async def _in_own_corpora(self, version: CollectionVersionRef, document: VersionRef) -> bool:
        """Whether `document` is in a corpus of the project `version` belongs to. A reader of
        the project may read its corpora, never another project's (S2): so a document of
        another project and one that does not exist read alike, with the same record
        reads: neither another project's collection nor where its document lives is returned."""
        records = self._context.records
        await records.ensure_ready()
        own = await records.collections.find(version.collection_id)
        if own is None:
            return False
        corpora = await records.collections.list_for_project(own.project_id, CollectionKind.CORPUS)
        return await records.item_locations.lives_in(
            document.item_id, [corpus.collection_id for corpus in corpora]
        )


def _unexercised(
    admission: CheckedInstanceData, content: FewShotExampleContent | None, *, anchors: bool
) -> str | None:
    """Why the example's evidence cannot be rehearsed, settled at its version, and what gives
    it (P-B); `None` if it can."""
    if admission.status is not CheckStatus.PASSED:
        return "its output would not be accepted."
    if content is None or content.source is None or SEGMENT_SEPARATOR not in content.source:
        return (
            "the example names no passage its text is quoted from. Give it the passage that "
            "says it as its source, in a new version of the data model."
        )
    if not anchors:
        return "quotes cannot be checked here."
    return None


def _example_content(
    store: VersionStore, check_id: str, codec: ItemFileCodec
) -> FewShotExampleContent | None:
    """The example item a test data check names, for its source and input text."""
    item = read_item_version(store, VersionRef.parse(check_id), codec)
    return item.content if isinstance(item, FewShotExampleVersion) else None
