"""Runs `builtin:merge_corpus_import@1` (`import_merge_catalogue.py`): the import Run's own
merge of the corpus change set it proposed. Once merged, the Run's earlier import proposals
into the same corpus are scrapped: the improved conversion replaced them (the image check of
walk 12, N20). Only those the Run alone proposed and nobody discussed or reviewed elsewhere
(module B's `change_sets_of_runs`), so nothing a person or another Run proposed is touched.

The tool's frozen inputs name the proposal and the findings step's answer, and the turn
records the entry the answer was read from: the merge runs as the person who wrote it, never
as the Thread's host or the server (ADR-0026-D2), and module A answers, as for the Reviews
page's merge, whether they may merge it alone (`ChangeSetCuration.merges_corpus_change`). B's
merge of a merged change set reports it again, so running the tool after a stop never merges
twice. Where they may not, or the import's impact needs an acknowledgement, the import waits
for a curator on the Reviews page, and the Run's goal (`change_set_merged`) reads that merge
when it comes (`review_outcomes.py`).

Given the rules the Run proposed ("Improve the segmentation"), it merges them first, through
module A's standing and module B's review merge, as the Reviews page would, and only then the
import: where the person may merge neither alone, nothing is merged and the Run waits; where
the import is refused after the rules merged, the outcome or the error says the rules are
merged and the import is not (the orchestrator, 14 Dec).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.content.public.process import ValueKind
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetKeep
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, UserId
from dmw.kernel.refs import GitObjectId
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.preparation.step_catalogue.import_merge_catalogue import (
    FINDINGS_ANSWER_INPUT,
    IMPORT_MERGE_OUTPUT,
    MERGE_CHOICE,
    PROPOSED_IMPORT_INPUT,
    PROPOSED_RULES_INPUT,
    ImportMergeOutcome,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.authorizing_answers import authorizing_answer
from dmw.threads.services.turns.review_subjects import reviewed_change_set

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import ChangeSetCuration
    from dmw.threads.services.thread_log.log import ThreadLog

REPLACED_IN_THE_RUN: Final = "Replaced by the import merged later in the same Run."
_OPEN_STATES: Final = frozenset({"open", "sent_back"})
CHOSEN_IN_THE_RUN: Final = "Chosen in the Run by the person who checked the findings."
"""The merge reason when that person wrote no comment: a review merge needs one, and choosing
"merge" in the Run is the reason."""
_HANDED_TO_CURATORS: Final = frozenset(
    {ErrorCode.PERMISSION_DENIED, ErrorCode.REVIEW_ACKNOWLEDGEMENT_REQUIRED}
)


@final
class CorpusImportMerges:
    __slots__ = ("_content", "_curation", "_log", "_storage")

    def __init__(
        self,
        content: ContentModule,
        storage: ThreadsStorage,
        log: ThreadLog,
        curation: ChangeSetCuration | None,
    ) -> None:
        self._content = content
        self._storage = storage
        self._log = log
        self._curation = curation

    async def run(
        self, turn: TurnRecord, request: ToolTurnRequestedPayload
    ) -> dict[str, ToolValue]:
        found = await authorizing_answer(
            self._storage, self._log, turn, request, FINDINGS_ANSWER_INPUT
        )
        if found is None:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The merge step's answer input is no person's answer.",
                details={"input": FINDINGS_ANSWER_INPUT},
            )
        if found.answer.choice != MERGE_CHOICE:
            return _outcome(ImportMergeOutcome.NOT_MERGED)
        proposal = _proposal(request, PROPOSED_IMPORT_INPUT, "corpus")
        rules = (
            _proposal(request, PROPOSED_RULES_INPUT, "project_content")
            if PROPOSED_RULES_INPUT in request.run.inputs
            else None
        )
        change_set_id = ChangeSetId.parse(proposal.change_set_id)
        _, corpus = await self._content.corpus_change_sets.corpus_change_set(change_set_id)
        if corpus.project_id != turn.project_id:
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "The import belongs to another project than the Thread.",
                details={"change_set_id": str(change_set_id)},
            )
        if self._curation is None:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Curation answers are not connected.")
        actor = UserId.parse(found.author.user_id)
        reason = found.answer.comment or CHOSEN_IN_THE_RUN
        if not await self._curation.merges_corpus_change(actor, change_set_id):
            return _outcome(ImportMergeOutcome.WAITING_FOR_CURATOR)
        if rules is not None and not await self._merged_rules(
            self._curation, turn, actor, rules, reason
        ):
            return _outcome(ImportMergeOutcome.WAITING_FOR_CURATOR)
        try:
            await self._content.corpus_change_sets.merge(
                change_set_id,
                reviewed_head=GitObjectId.parse(proposal.head),
                actor=actor,
                reason=reason,
            )
        except DmwError as error:
            if rules is not None and error.code not in _HANDED_TO_CURATORS:
                raise DmwError(
                    error.code,
                    f"The rules are merged; the import is not: {error.message}",
                    details={**error.details, "rules_merged": True},
                    cause=error,
                ) from error
            if error.code not in _HANDED_TO_CURATORS:
                raise
            return _outcome(
                ImportMergeOutcome.WAITING_FOR_CURATOR
                if rules is None
                else ImportMergeOutcome.RULES_MERGED_IMPORT_WAITING
            )
        await self._withdraw_earlier_imports(turn, change_set_id, corpus.collection_id, actor)
        return _outcome(ImportMergeOutcome.MERGED)

    async def _withdraw_earlier_imports(
        self, turn: TurnRecord, merged: ChangeSetId, corpus: CollectionId, actor: UserId
    ) -> None:
        """Scrap the Run's other open imports into `corpus` that only the Run proposed."""
        content = self._content
        for found in await content.run_proposal_erasure.change_sets_of_runs([turn.thread_id]):
            earlier = ChangeSetId.parse(found.change_set_id)
            if (
                earlier == merged
                or found.via != "proposed"
                or found.state not in _OPEN_STATES
                or set(found.keeps) != {ChangeSetKeep.STATE}
            ):
                continue
            try:
                _, into = await content.corpus_change_sets.corpus_change_set(earlier)
            except DmwError as error:
                if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                    raise
                continue  # the Run's rules, a change set of project content
            if into.collection_id == corpus:
                await content.corpus_change_sets.scrap(
                    earlier, actor=actor, reason=REPLACED_IN_THE_RUN
                )

    async def _merged_rules(
        self,
        curation: ChangeSetCuration,
        turn: TurnRecord,
        actor: UserId,
        rules: ChangeSetResult,
        reason: str,
    ) -> bool:
        """Merge the proposed rules, a change set of the Run's project, as `actor`, by module
        A's standing and module B's review merge with every check it runs; `False` where they
        are a curator's to merge."""
        content = self._content
        change_set_id = await reviewed_change_set(content, turn.project_id, rules)
        try:
            standing = await curation.standing(
                turn.project_id,
                actor,
                await content.project_change_sets.touched_items(change_set_id),
                ReviewDecisionKind.MERGE,
                change_set_id=change_set_id,
            )
            await content.reviews.merge(
                change_set_id,
                reviewed_head=GitObjectId.parse(rules.head),
                covered_items=standing.covered_items,
                acknowledgement=None,
                reason=reason,
                actor=actor,
                reviewer_grants=standing.grants,
                second_reviewer_required=standing.second_reviewer_required,
            )
        except DmwError as error:
            if error.code not in _HANDED_TO_CURATORS:
                raise
            return False
        return True


def _proposal(request: ToolTurnRequestedPayload, name: str, collection: str) -> ChangeSetResult:
    given = request.run.inputs.get(name)
    value = given.value if given is not None else None
    try:
        # A tool input holds the change set's fields; its output kind is the input's own.
        proposal = ChangeSetResult.model_validate(
            {**value, "output_kind": "change_set"} if isinstance(value, dict) else value
        )
    except ValidationError as error:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            f"The merge step's {name} input holds no change set.",
            details={"input": name},
            cause=error,
        ) from error
    if proposal.collection != collection:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            f"The merge step's {name} input is no {collection.replace('_', ' ')} change set.",
            details={"input": name},
        )
    return proposal


def _outcome(outcome: ImportMergeOutcome) -> dict[str, ToolValue]:
    value = outcome.value
    return {
        IMPORT_MERGE_OUTPUT: ToolValue(
            kind=ValueKind.TEXT, value=value, digest=tool_value_digest(value)
        )
    }
