import { useState, type Dispatch } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import { actionAvailable, curatesNone, offeredActions, primaryAction, servedAction, type DecisionAction } from "../state/decisionRules";
import type { ReviewPageEvent, ReviewPageState } from "../state/reviewPageState";
import CheckVersionButton from "../checks/CheckVersionButton";
import { useCheckOnOpen } from "../checks/useCheckOnOpen";
import { ACTION_LABEL_KEYS } from "./decisionLabels";
import { WorkspaceLink } from "../../../shell/workspace";
import { appPaths } from "../../../shared/routing/appPaths";
import DecisionForm from "./DecisionForm";

/**
 * The decision, kept in view at the top of the review (UX-25, curation-ui.md CU-7), and the page's one answer to what to
 * do now (3 Dec, IM-DATA-MODEL: "first: What to do here now"): module B's next step as one sentence, the sections it
 * covers by name, its action first, then the caller's other actions. An unchecked head is checked as the review opens,
 * for whoever may check it (`useCheckOnOpen`); "Check this version" is offered only where that start failed. An action
 * opens a short form below the bar for its comment, and for a merge the acknowledgement, before it is sent.
 */
export default function DecisionBar({
  review,
  state,
  dispatch,
  unmarked,
  prefill,
  requested,
  findings,
  onOpenUnit,
  onChanged,
}: {
  review: Review;
  state: ReviewPageState;
  dispatch: Dispatch<ReviewPageEvent>;
  unmarked: number;
  prefill: string;
  /** An action asked for by key (`a`, `r`, `m`), with a count so the same key opens it again. */
  requested: { readonly action: DecisionAction; readonly count: number } | null;
  /** The units that show and clear what the confirmation covers (`findingUnits`), by name. */
  findings: readonly { readonly key: string; readonly name: string }[];
  onOpenUnit: (key: string) => void;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const submission = useSubmission();
  const checking = useCheckOnOpen(review, onChanged);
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
  // Module B's next step; findings only to look at and unmarked units decide nothing (3 Dec).
  const step = review.openDecisions.nextStep;
  const primary = primaryAction(actions, review, state);
  const approvals = review.openDecisions.approvalItems.length;
  // One who curates none of it waits for a curator, not for "another" one; who that is, the project's rules say.
  const waitsForCurator = step === "approvals" && review.summary.callerCurates.length === 0;
  const sentence =
    step === "check" && checking.status === "submitting"
      ? t("reviews.decisions.next.checking")
      : t(waitsForCurator ? "reviews.decisions.next.curatorApprovals" : `reviews.decisions.next.${step}`, { count: approvals });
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
          <span className={classNames("font-semibold", step === "merge" ? "app-status-text-success" : "app-status-text-error")}>
            {sentence}
          </span>
          {waitsForCurator ? (
            <>
              {" "}
              <WorkspaceLink route={appPaths.projectSettingsRules()} className="app-link underline">
                {t("reviews.decisions.next.whoApproves")}
              </WorkspaceLink>
            </>
          ) : null}
          {/* Where each open finding is shown and cleared, by name and no number (#241): a count beside fewer links read as stuck. */}
          {step === "confirm"
            ? findings.map((finding, index) => (
                <span key={finding.key}>
                  {index === 0 ? " " : ", "}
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
        </p>
        <div className="ml-auto flex flex-wrap justify-end gap-2">
          {/* Only where the review's own start failed; one who may not check sees the sentence alone (R-3). */}
          {step === "check" && checking.status === "failed" ? <CheckVersionButton review={review} onChanged={onChanged} /> : null}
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
