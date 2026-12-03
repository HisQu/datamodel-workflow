import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { getCandidates } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { getReview } from "../../../api/content/reviewsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useReportShown } from "../../../shared/loading/shownToConfirm";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ItemUnit from "../focus/ItemUnit";
import ChecksPanel from "./ChecksPanel";
import DecisionHistory from "./DecisionHistory";
import MergedVersion from "./MergedVersion";

/**
 * A change set where a step of its Run reviews it (ADR-0031 D4; IM-THREAD: "A review is a step of its Run and opens
 * there, never as a separate page"): what its author wrote it for, such as each drafted question's evidence; each
 * changed item as the review page shows it; then the checks of its head with their findings; once decided, first the
 * decisions, and once merged, before them, the version the merge made and what to make again. It only shows; the
 * step's own answer confirms it or talks with the agent.
 */
export default function ReviewedChangeSet({ changeSetId }: { changeSetId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => getReview(changeSetId, signal), [changeSetId]);
  const { state, reload } = useLoad(load);
  // A step that asks to confirm this change set waits until it is shown.
  useReportShown(state);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  const review = state.value;
  const decided = review.changeSet.state === "merged" || review.changeSet.state === "scrapped";
  const merge = review.changeSet.state === "merged" ? review.changeSet.merge : null;
  return (
    <div className="mt-1 space-y-3">
      {/* What the merge made and what to do next leads once merged (3 Dec: "why does my version not update"). */}
      {merge === null ? null : <MergedVersion review={review} mergeCommit={merge.mergeCommit} />}
      {/* A decided review reads here, in its Run, with the decisions taken on it (#242; IM-THREAD, F143): read-only, as
          the review's own history shows them; the merge line of the Run's log leads here. */}
      {decided ? <DecidedHistory review={review} /> : null}
      {review.changeSet.description === "" ? null : <MarkdownRenderer content={review.changeSet.description} className="app-markdown text-sm" />}
      <ul className="space-y-2">
        {review.items.map((item) => (
          <li key={item.itemId} className="app-card p-3">
            <ItemUnit item={item} review={review} edits={null} />
          </li>
        ))}
      </ul>
      <ChecksPanel review={review} />
    </div>
  );
}

/** The decided review's history with its possible duplicates, read as the review reads them; the decisions show while they load. */
function DecidedHistory({ review }: { review: Review }) {
  const changeSetId = review.changeSet.changeSetId;
  const load = useCallback((signal: AbortSignal) => getCandidates(changeSetId, signal), [changeSetId]);
  const candidates = useLoad(load);
  return (
    <>
      <DecisionHistory review={review} candidates={candidates.state.status === "loaded" ? candidates.state.value : null} />
      {candidates.state.status === "failed" ? <ErrorNotice error={candidates.state.error} onRetry={candidates.reload} compact={true} /> : null}
    </>
  );
}
