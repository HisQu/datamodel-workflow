import { useState, type Dispatch } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import { actionAvailable, curatesNone, offeredActions, primaryAction, servedAction, type DecisionAction } from "../state/decisionRules";
import { blockingCount, type ReviewPageEvent, type ReviewPageState } from "../state/reviewPageState";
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
  openCount,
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
  /** Open decisions, as v1's counter (curation-ui.md CU-2). */
  openCount: number;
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
  const open = openCount;
  const primary = primaryAction(actions, review, state, open);
  const blocking = blockingCount(review);
  const busy = submission.state.status === "submitting";
  const uncovered = review.summary.uncovered.length;
  // Merge says the reason its command refuses with first (module B's order).
  const mergeRefusal = servedAction(review, "merge")?.refusal;
  const mergeReason =
    mergeRefusal === "merge_blocked" ? t("reviews.mergeBlocks.explanation") : mergeRefusal === "approvals_missing" ? t("reviews.merge.waiting", { count: uncovered }) : undefined;

  return (
    // The bar is its own size container: the summary sits beside the buttons only where the bar itself is wide, and never
    // narrower than a readable line, so the buttons wrap below it. By the window's width (`xl:`) it shared a row with
    // them in a Run column narrowed for the margins and wrapped one word per line under them (Johannes, 4 Nov 14:31).
    <section data-decision-bar className="app-card sticky top-0 z-20 space-y-2 p-3 shadow-md [container-type:inline-size]" aria-label={t("reviews.decisions.barLabel")}>
      <div className="flex flex-wrap items-center gap-2">
        <p className="min-w-0 basis-full text-sm pane-lg:min-w-[18rem] pane-lg:basis-0 pane-lg:flex-1" role="status">
          <span className={classNames("font-semibold", review.mergeBlocks.blocked || blocking > 0 ? "app-status-text-error" : "app-status-text-success")}>
            {review.mergeBlocks.blocked ? t("reviews.mergeBlocks.title") : blocking > 0 ? t("reviews.summary.blocking", { count: blocking }) : t("reviews.summary.nothingBlocking")}
          </span>
          {/* Where each counted finding is shown and cleared (#241): counted with no way to it, it read as a stuck count. */}
          {blocking > 0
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
          {uncovered > 0 ? <span className="app-text-muted">. {t("reviews.summary.approvalsMissing", { count: uncovered })}</span> : null}
          {/* While decisions are open, their count stands on the way to them, below; once none is, here. */}
          {open > 0 ? null : <Chip tone="success" className="ml-2 whitespace-nowrap">{t("reviews.curation.openDecisions", { count: open })}</Chip>}
        </p>
        <div className="ml-auto flex flex-wrap justify-end gap-2">
          {/* The one way to the next open decision (OW-10); `n` does the same. While decisions are open it is the primary
              action, with their count, and no decision is (`primaryAction`; Johannes, 4 Nov 19:22: "guided clearly"). */}
          <AppButton size="sm" variant={open > 0 ? "primary" : "ghost"} disabled={open === 0} aria-keyshortcuts="n" onClick={onNextOpen}>
            {t("reviews.curation.nextUnresolved")}
            {open > 0 ? <span className="tabular-nums">· {open}</span> : null}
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

