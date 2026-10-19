import { useState, type Dispatch } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import { decideOnReview, mergeReview, resubmitChangeSet, type DecisionRequestKind } from "../../../api/content/reviewsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { useMemberNames } from "../../threads/data/useMemberNames";
import { mergeReady, type ReviewPageEvent, type ReviewPageState } from "../state/reviewPageState";

const DECISIONS: readonly DecisionRequestKind[] = ["approve", "request_changes", "scrap"];

/**
 * Curator decisions on exactly the head shown (R-1), and the merge (R-2, R-3): with open
 * conflicts or failing checks, the merging curator acknowledges them, and the note is
 * recorded with the merge. A proposer resubmits a change set that was sent back.
 */
export default function DecisionPanel({
  review,
  state,
  dispatch,
  onChanged,
}: {
  review: Review;
  state: ReviewPageState;
  dispatch: Dispatch<ReviewPageEvent>;
  onChanged: () => void;
}) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(review.changeSet.projectId);
  const projects = useProjects();
  const submission = useSubmission();
  const [comment, setComment] = useState("");
  const [note, setNote] = useState("");
  const changeSet = review.changeSet;
  const canDecide = review.summary.callerCovered.length > 0 && (changeSet.state === "open" || changeSet.state === "sent_back");
  const run = (action: () => Promise<unknown>) => {
    submission.submit(async () => {
      await action();
      setComment("");
      setNote("");
      onChanged();
    });
  };
  const busy = submission.state.status === "submitting";
  const needsNote = review.openFindings.needsAcknowledgement;

  return (
    <section className="app-card space-y-3 p-3" aria-labelledby="review-decisions">
      <h3 id="review-decisions" className="app-title text-base font-semibold">{t("reviews.decisions.title")}</h3>
      {review.decisions.length === 0 ? <p className="app-text-muted text-sm">{t("reviews.decisions.none")}</p> : null}
      <ul className="space-y-1 text-sm">
        {review.decisions.map((decision) => (
          <li key={decision.decisionId} className={decision.outdated ? "app-text-muted" : ""}>
            <span className="font-semibold">{t(`reviews.decisions.kinds.${decision.kind}`)}</span>{" "}
            {t("reviews.decisions.by", { name: people.nameOf(decision.reviewer), time: formatTimeAgo(decision.at, i18n.resolvedLanguage) })}
            {decision.outdated ? ` · ${t("reviews.decisions.outdated")}` : ""}
            {decision.comment !== "" ? <span> — {decision.comment}</span> : null}
            {decision.acknowledgementNote !== null ? (
              <span className="app-text-muted"> · {t("reviews.decisions.acknowledged", { note: decision.acknowledgementNote })}</span>
            ) : null}
          </li>
        ))}
      </ul>
      {canDecide ? (
        <div className="space-y-2">
          <textarea
            className={FORM_COMPACT_CONTROL_CLASS}
            rows={2}
            value={comment}
            aria-label={t("reviews.decisions.comment")}
            placeholder={t("reviews.decisions.comment")}
            onChange={(event) => {
              setComment(event.target.value);
            }}
          />
          <div className="flex flex-wrap gap-2">
            {DECISIONS.map((kind) => (
              <AppButton
                key={kind}
                size="sm"
                variant={kind === "scrap" ? "danger" : "secondary"}
                disabled={busy || (kind !== "approve" && comment.trim() === "") || (kind !== "scrap" && changeSet.state !== "open")}
                onClick={() => {
                  run(() => decideOnReview(changeSet.changeSetId, { kind, reviewedHead: review.head, comment: comment.trim() }));
                }}
              >
                {t(`reviews.decisions.actions.${kind}`)}
              </AppButton>
            ))}
          </div>
        </div>
      ) : changeSet.state === "open" || changeSet.state === "sent_back" ? (
        <p className="app-text-muted text-sm">{t("reviews.decisions.notCurator")}</p>
      ) : null}
      {changeSet.state === "open" && review.summary.callerCovered.length > 0 ? (
        <div className="app-surface space-y-2 rounded border p-2">
          <h4 className="app-subsection-title text-sm">{t("reviews.merge.title")}</h4>
          {!review.summary.callerCanMerge ? <p className="app-text-muted text-sm">{t("reviews.merge.waiting", { count: review.summary.uncovered.length })}</p> : null}
          {needsNote ? (
            <>
              <label className="flex items-start gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={state.acknowledged}
                  onChange={(event) => {
                    dispatch({ type: "acknowledgementChanged", acknowledged: event.target.checked });
                  }}
                />
                <span>
                  {t("reviews.merge.acknowledge", {
                    conflicts: review.openFindings.conflictFindingCount,
                    checks: review.openFindings.failingCheckIds.length + review.openFindings.notRunnableCheckIds.length,
                  })}
                </span>
              </label>
              <input
                className={FORM_COMPACT_CONTROL_CLASS}
                value={note}
                aria-label={t("reviews.merge.note")}
                placeholder={t("reviews.merge.note")}
                onChange={(event) => {
                  setNote(event.target.value);
                }}
              />
            </>
          ) : null}
          <AppButton
            variant="primary"
            size="sm"
            disabled={busy || !mergeReady(review, state) || (needsNote && note.trim() === "")}
            onClick={() => {
              run(() =>
                mergeReview(changeSet.changeSetId, {
                  reviewedHead: review.head,
                  reason: comment.trim() || t("reviews.merge.defaultReason"),
                  acknowledgement: needsNote
                    ? { checkRunId: review.checks?.checkRunId ?? null, conflictCheckId: review.conflictCheck?.conflictCheckId ?? null, note: note.trim() }
                    : null,
                }),
              );
            }}
          >
            {t("reviews.merge.action")}
          </AppButton>
        </div>
      ) : null}
      {changeSet.state === "sent_back" && chosenProjectPermits(projects, "propose_change") ? (
        <AppButton
          size="sm"
          disabled={busy}
          onClick={() => {
            run(() => resubmitChangeSet(changeSet.changeSetId, comment.trim() || t("reviews.decisions.resubmitReason")));
          }}
        >
          {t("reviews.decisions.resubmit")}
        </AppButton>
      ) : null}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} onRetry={onChanged} /> : null}
    </section>
  );
}
