import { useState, type Dispatch } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import { actionAvailable, callerCanDecide, offeredActions, primaryAction, type DecisionAction } from "../state/decisionRules";
import { blockingCount, openItemIds, type ReviewPageEvent, type ReviewPageState } from "../state/reviewPageState";
import { ACTION_LABEL_KEYS } from "./decisionLabels";
import DecisionForm from "./DecisionForm";

/**
 * The decision, kept in view at the top of the review (UX-25, curation-ui.md CU-7): what
 * still blocks a merge, "next open item", and the caller's actions. An action opens a short
 * form below the bar for its comment, and for a merge the acknowledgement, before it is sent.
 */
export default function DecisionBar({
  review,
  state,
  dispatch,
  onNextOpen,
  onChanged,
}: {
  review: Review;
  state: ReviewPageState;
  dispatch: Dispatch<ReviewPageEvent>;
  onNextOpen: () => void;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const projects = useProjects();
  const submission = useSubmission();
  const [pending, setPending] = useState<DecisionAction | null>(null);
  const changeSet = review.changeSet;
  if (changeSet.state === "merged" || changeSet.state === "scrapped") {
    return <p className="app-text-muted text-sm">{t(`reviews.summary.closed.${changeSet.state}`)}</p>;
  }
  const actions = offeredActions(review, chosenProjectPermits(projects, "propose_change"));
  const primary = primaryAction(actions, review, state);
  const blocking = blockingCount(review);
  const open = openItemIds(review, state).length;
  const busy = submission.state.status === "submitting";
  const uncovered = review.summary.uncovered.length;

  return (
    <section className="app-card sticky top-0 z-10 space-y-2 p-3 shadow-md" aria-label={t("reviews.decisions.barLabel")}>
      <div className="flex flex-wrap items-center gap-2">
        <p className="min-w-0 basis-full text-sm xl:basis-0 xl:flex-1" role="status">
          <span className={classNames("font-semibold", blocking > 0 ? "app-status-text-error" : "app-status-text-success")}>
            {blocking > 0 ? t("reviews.summary.blocking", { count: blocking }) : t("reviews.summary.nothingBlocking")}
          </span>
          {uncovered > 0 ? <span className="app-text-muted">. {t("reviews.summary.approvalsMissing", { count: uncovered })}</span> : null}
        </p>
        <div className="ml-auto flex flex-wrap justify-end gap-2">
          <AppButton size="sm" variant="ghost" disabled={open === 0} title={t("reviews.summary.openItems", { count: open })} onClick={onNextOpen}>
            {t("reviews.summary.nextOpen")}
          </AppButton>
          {actions.map((action) => (
            <AppButton
              key={action}
              size="sm"
              variant={action === primary ? "primary" : action === "scrap" ? "ghost" : "secondary"}
              className={action === "scrap" ? "app-status-text-error" : undefined}
              aria-expanded={pending === action}
              disabled={busy || !actionAvailable(action, review, state)}
              title={action === "merge" && !review.summary.callerCanMerge ? t("reviews.merge.waiting", { count: uncovered }) : undefined}
              onClick={() => {
                setPending(pending === action ? null : action);
              }}
            >
              {t(ACTION_LABEL_KEYS[action])}
            </AppButton>
          ))}
        </div>
      </div>
      {!callerCanDecide(review) ? <p className="app-text-muted text-sm">{t("reviews.decisions.notCurator")}</p> : null}
      {pending !== null ? (
        <DecisionForm
          key={pending}
          action={pending}
          review={review}
          state={state}
          dispatch={dispatch}
          submission={submission}
          onCancel={() => {
            setPending(null);
          }}
          onSent={() => {
            setPending(null);
            onChanged();
          }}
        />
      ) : null}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} onRetry={onChanged} compact={true} /> : null}
    </section>
  );
}

