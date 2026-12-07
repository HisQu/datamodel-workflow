import { useState, type Dispatch } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import { actionAvailable, curatesNone, offeredActions, primaryAction, servedAction, type DecisionAction } from "../state/decisionRules";
import type { ReviewPageEvent, ReviewPageState } from "../state/reviewPageState";
import { ACTION_LABEL_KEYS } from "./decisionLabels";
import DecisionForm from "./DecisionForm";
import Chip from "../../../ui/feedback/Chip";

/**
 * The decision, kept in view at the top of the review (UX-25, curation-ui.md CU-7): what
 * still blocks a merge, "next open item", and the caller's actions. An action opens a short
 * form below the bar for its comment, and for a merge the acknowledgement, before it is sent.
 */
export default function DecisionBar({
  review,
  state,
  dispatch,
  hasUnresolved,
  unmarked,
  prefill,
  requested,
  findings,
  onNextOpen,
  onOpenUnit,
  onChanged,
}: {
  review: Review;
  state: ReviewPageState;
  dispatch: Dispatch<ReviewPageEvent>;
  /** Whether "Next unresolved" has a unit to go to: reading aid, not a decision. */
  hasUnresolved: boolean;
  unmarked: number;
  prefill: string;
  /** An action asked for by key (`a`, `r`, `m`), with a count so the same key opens it again. */
  requested: { readonly action: DecisionAction; readonly count: number } | null;
  /** The units that show and clear the findings counted here (`findingUnits`), by name. */
  findings: readonly { readonly key: string; readonly name: string }[];
  onNextOpen: () => void;
  onOpenUnit: (key: string) => void;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const submission = useSubmission();
  const actions = offeredActions(review);
  const [pending, setPending] = useState<DecisionAction | null>(null);
  // A key asks for an action; open its form once per request (state adjusted while rendering).
  const [answered, setAnswered] = useState(requested);
  if (answered !== requested) {
    setAnswered(requested);
    if (requested !== null && actions.includes(requested.action) && actionAvailable(requested.action, review, state)) {
      setPending(requested.action);
    }
  }
  const changeSet = review.changeSet;
  if (changeSet.state === "merged" || changeSet.state === "scrapped") {
    return <p className="app-text-muted text-sm">{t(`reviews.summary.closed.${changeSet.state}`)}</p>;
  }
  // Module B's count of what admission still requires; findings only to look at never count (3 Dec).
  const decisions = review.openDecisions;
  const primary = primaryAction(actions, review, state);
  // A question without an expected answer is named as one, never counted as a finding (#241).
  const covered = [
    decisions.coveredFindings > 0 || decisions.coveredQuestions === 0 ? t("reviews.summary.blocking", { count: decisions.coveredFindings }) : null,
    decisions.coveredQuestions > 0 ? t("reviews.summary.questions", { count: decisions.coveredQuestions }) : null,
  ].filter((part) => part !== null);
  const headline = decisions.blocked
    ? t("reviews.mergeBlocks.title")
    : decisions.confirmation
      ? covered.join(" · ")
      : t("reviews.summary.nothingStops");
  const approvals = decisions.approvalItems.length;
  const busy = submission.state.status === "submitting";
  // Merge says the reason its command refuses with first (module B's order).
  const mergeRefusal = servedAction(review, "merge")?.refusal;
  const mergeReason =
    mergeRefusal === "merge_blocked" ? t(review.mergeBlocks.unchecked ? "reviews.mergeBlocks.unchecked" : "reviews.mergeBlocks.explanation") : mergeRefusal === "approvals_missing" ? t("reviews.merge.waiting", { count: approvals }) : undefined;

  return (
    // The bar is its own size container: the summary sits beside the buttons only where the bar itself is wide, and never
    // narrower than a readable line, so the buttons wrap below it. By the window's width (`xl:`) it shared a row with
    // them in a Run column narrowed for the margins and wrapped one word per line under them (Johannes, 4 Nov 14:31).
    <section data-decision-bar className="app-card sticky top-0 z-20 space-y-2 p-3 shadow-md [container-type:inline-size]" aria-label={t("reviews.decisions.barLabel")}>
      <div className="flex flex-wrap items-center gap-2">
        <p className="min-w-0 basis-full text-sm pane-lg:min-w-[18rem] pane-lg:basis-0 pane-lg:flex-1" role="status">
          <span className={classNames("font-semibold", decisions.blocked || decisions.confirmation ? "app-status-text-error" : "app-status-text-success")}>
            {headline}
          </span>
          {/* Where each counted finding is shown and cleared (#241): counted with no way to it, it read as a stuck count. */}
          {decisions.confirmation
            ? findings.map((finding, index) => (
                <span key={finding.key}>
                  {index === 0 ? ": " : ", "}
                  <button
                    type="button"
                    className="app-link underline"
                    onClick={() => {
                      onOpenUnit(finding.key);
                    }}
                  >
                    {finding.name}
                  </button>
                </span>
              ))
            : null}
          {approvals > 0 ? <span className="app-text-muted">. {t("reviews.summary.approvalsMissing", { count: approvals })}</span> : null}
          {/* Only what merge admission requires counts (3 Dec: "do i need to go through 62 manually"). */}
          <Chip tone={decisions.count === 0 ? "success" : "warning"} className="ml-2 whitespace-nowrap">
            {t("reviews.curation.openDecisions", { count: decisions.count })}
          </Chip>
        </p>
        <div className="ml-auto flex flex-wrap justify-end gap-2">
          {/* The way through the units worth reading (OW-10); `n` does the same. The decisions lead through the actions. */}
          <AppButton size="sm" variant="ghost" disabled={!hasUnresolved} aria-keyshortcuts="n" onClick={onNextOpen}>
            {t("reviews.curation.nextUnresolved")}
          </AppButton>
          {actions.map((action) => (
            <AppButton
              key={action}
              size="sm"
              variant={action === primary ? "primary" : action === "scrap" ? "ghost" : "secondary"}
              className={action === "scrap" ? "app-status-text-error" : undefined}
              aria-expanded={pending === action}
              disabled={busy || !actionAvailable(action, review, state)}
              // A merge that waits says why on hover and on focus, as every unavailable action does (P-B).
              unavailable={action === "merge" && !busy && !actionAvailable(action, review, state) ? mergeReason : undefined}
              onClick={() => {
                setPending(pending === action ? null : action);
              }}
            >
              {t(ACTION_LABEL_KEYS[action])}
            </AppButton>
          ))}
        </div>
      </div>
      {curatesNone(review) ? <p className="app-text-muted text-sm">{t("reviews.decisions.notCurator")}</p> : null}
      {pending !== null && actions.includes(pending) && actionAvailable(pending, review, state) ? (
        <DecisionForm
          key={`${pending}:${review.head}`}
          action={pending}
          review={review}
          state={state}
          dispatch={dispatch}
          submission={submission}
          unmarked={unmarked}
          prefill={prefill}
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

