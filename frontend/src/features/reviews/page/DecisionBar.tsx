import { resubmitChangeSet } from "../../../api/content/reviewsApi";
import { ChevronDownIcon } from "@heroicons/react/20/solid";
import { useState, type Dispatch } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import MenuButton, { type MenuItem } from "../../../ui/overlays/MenuButton";
import { classNames } from "../../../ui/styles/classNames";
import {
  actionAvailable,
  curatesNone,
  offeredActions,
  primaryAction,
  servedAction,
  stepTakesNoDecision,
  type DecisionAction,
} from "../state/decisionRules";
import type { ReviewPageEvent, ReviewPageState } from "../state/reviewPageState";
import CheckVersionButton from "../checks/CheckVersionButton";
import type { DecisionRequest } from "./useDecisionOpeners";
import { useCheckOnOpen } from "../checks/useCheckOnOpen";
import { ACTION_LABEL_KEYS } from "./decisionLabels";
import { useSignedInUserId } from "../../../session/sessionContext";
import { WorkspaceLink } from "../../../shell/workspace";
import { appPaths } from "../../../shared/routing/appPaths";
import DecisionForm from "./DecisionForm";
import { sendDecision } from "./decisionRequests";
import { NO_CHANGED_BUMPS } from "../../versions";

/**
 * The decision, kept in view at the top of the review (UX-25, curation-ui.md CU-7), and the page's one answer to what to
 * do now (3 Dec, IM-DATA-MODEL: "first: What to do here now"): module B's next step as one sentence, the sections it
 * covers by name, its action first, then the caller's other actions. An unchecked head is checked as the review opens,
 * for whoever may check it (`useCheckOnOpen`); "Check this version" is offered only where that start failed, with why.
 * An action opens a short form below the bar for its comment, and for a merge the acknowledgement, before it is sent.
 * Where the step that decides it takes no decision now, one line says so in place of the next step.
 */
export default function DecisionBar({
  review,
  state,
  dispatch,
  unmarked,
  prefill,
  requested,
  findings,
  readableRun,
  onOpenUnit,
  onChanged,
}: {
  review: Review;
  state: ReviewPageState;
  dispatch: Dispatch<ReviewPageEvent>;
  unmarked: number;
  prefill: string;
  /** An action asked for by key (`a`, `r`, `m`), with a count so the same key opens it again. */
  requested: DecisionRequest | null;
  /** The units that show and clear what the confirmation covers (`findingUnits`), by name. */
  findings: readonly { readonly key: string; readonly name: string }[];
  /** The deciding step's Run, where the page could read it and is not in it. */
  readableRun?: string | undefined;
  onOpenUnit: (key: string) => void;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const submission = useSubmission();
  const checking = useCheckOnOpen(review, onChanged);
  const actions = offeredActions(review, useSignedInUserId());
  const [pending, setPending] = useState<DecisionAction | null>(null);
  // A key or a block's remedy asks for an action; open its form once per request (state adjusted while rendering),
  // never over a decision being sent, whose form it would replace (#336).
  const [answered, setAnswered] = useState(requested);
  if (answered !== requested) {
    setAnswered(requested);
    const sending = submission.state.status === "submitting";
    if (
      requested !== null &&
      !sending &&
      actions.includes(requested.action) &&
      actionAvailable(requested.action, review, state)
    ) {
      setPending(requested.action);
    }
  }
  const changeSet = review.changeSet;
  if (changeSet.state === "merged" || changeSet.state === "scrapped") {
    return <p className="app-text-muted text-sm">{t(`reviews.summary.closed.${changeSet.state}`)}</p>;
  }
  // Module B's next step; findings only to look at and unmarked units decide nothing (3 Dec). None while the deciding
  // step takes no answer; sent back, the revision it waits for says more.
  const undecidable = changeSet.state !== "sent_back" && stepTakesNoDecision(review);
  const step = undecidable ? null : review.openDecisions.nextStep;
  const primary = primaryAction(actions, review, state);
  const approvals = review.openDecisions.approvalItems.length;
  // Nothing stopping the merge is not said: the enabled Merge says it, and the review's lead says who may merge (14 Dec).
  // Sent back, it waits for its revision, which puts it in review again by itself (14 Dec).
  // One who curates none of it waits for a curator, not for "another" one; who that is, the project's rules say.
  const waitsForCurator = step === "approvals" && review.summary.callerCurates.length === 0;
  const sentence =
    changeSet.state === "sent_back"
      ? t("reviews.decisions.sentBack")
      : step === null
        ? t("refusals.step_not_answerable")
        : step === "merge"
          ? null
          : step === "check" && checking.status === "submitting"
            ? t("reviews.decisions.next.checking")
            : t(waitsForCurator ? "reviews.decisions.next.curatorApprovals" : `reviews.decisions.next.${step}`, {
                count: approvals,
              });
  const busy = submission.state.status === "submitting";
  // A merge takes one click, with DMW's proposed versions and no reason (14 Dec, "is this not redundant?"; no extra
  // confirmation by default). A note or other versions open behind "Merge with a note…"; findings to acknowledge open the form.
  const mergesAtOnce = !review.openFindings.needsAcknowledgement;
  // Merge says the reason its command refuses with first (module B's order).
  const mergeRefusal = servedAction(review, "merge")?.refusal;
  const mergeReason =
    mergeRefusal === "merge_blocked"
      ? t(review.mergeBlocks.unchecked ? "reviews.mergeBlocks.unchecked" : "reviews.mergeBlocks.explanation")
      : mergeRefusal === "approvals_missing"
        ? t("reviews.merge.waiting", { count: approvals })
        : undefined;
  // The bar keeps one line at a Run's step column (F7, 15 Dec): a note on the merge and Scrap open from one "More".
  const more: MenuItem[] = [
    ...(actions.includes("merge") && mergesAtOnce
      ? [
          {
            id: "mergeWithNote",
            label: t("reviews.decisions.mergeWithNote"),
            disabled: busy || !actionAvailable("merge", review, state),
            action: {
              kind: "select" as const,
              onSelect: () => {
                setPending("merge");
              },
            },
          },
        ]
      : []),
    ...(actions.includes("scrap")
      ? [
          {
            id: "scrap",
            label: t(ACTION_LABEL_KEYS.scrap),
            className: "app-status-text-error",
            disabled: busy || !actionAvailable("scrap", review, state),
            action: {
              kind: "select" as const,
              onSelect: () => {
                setPending("scrap");
              },
            },
          },
        ]
      : []),
  ];

  return (
    // The bar is its own size container: the summary sits beside the buttons only where the bar itself is wide, and never
    // narrower than a readable line, so the buttons wrap below it. By the window's width (`xl:`) it shared a row with
    // them in a Run column narrowed for the margins and wrapped one word per line under them (Johannes, 4 Nov 14:31).
    <section
      data-decision-bar
      className="app-card sticky top-0 z-20 space-y-2 p-3 shadow-md [container-type:inline-size]"
      aria-label={t("reviews.decisions.barLabel")}
    >
      <div className="flex flex-wrap items-center gap-2">
        <p
          className={classNames(
            "min-w-0 basis-full text-sm pane-lg:min-w-[18rem] pane-lg:basis-0 pane-lg:flex-1",
            sentence === null && step !== "confirm" ? "sr-only" : "",
          )}
          role="status"
        >
          <span
            className={classNames(
              "font-semibold",
              changeSet.state === "sent_back" || undecidable
                ? ""
                : step === "merge"
                  ? "app-status-text-success"
                  : "app-status-text-error",
            )}
          >
            {sentence}
          </span>
          {undecidable && readableRun !== undefined ? (
            <>
              {" "}
              <WorkspaceLink route={appPaths.thread(readableRun)} className="app-link underline">
                {t("data.readingRounds.openRun")}
              </WorkspaceLink>
            </>
          ) : null}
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
          {review.openDecisions.nextStep === "check" && checking.status === "failed" ? (
            <CheckVersionButton review={review} onChanged={onChanged} failedStart={checking.error} />
          ) : null}
          {actions
            .filter((action) => action !== "scrap")
            .map((action) => (
              <AppButton
                key={action}
                size="sm"
                // While a form is open its own submit is the one primary action, and the action it is for reads as open (R3).
                variant={pending === null && action === primary ? "primary" : "secondary"}
                className={pending === action ? "app-text-accent font-semibold" : undefined}
                aria-expanded={pending === action}
                disabled={busy || !actionAvailable(action, review, state)}
                // A merge that waits says why on hover and on focus, as every unavailable action does (P-B).
                unavailable={
                  action === "merge" && !busy && !actionAvailable(action, review, state) ? mergeReason : undefined
                }
                onClick={() => {
                  // A resubmit asks nothing more: one click hands it in (14 Dec, "is this not redundant?"); so does a merge.
                  if (action === "resubmit") {
                    submission.submit(async () => {
                      await resubmitChangeSet(changeSet.changeSetId, t("reviews.decisions.resubmitReason"));
                      onChanged();
                    });
                    return;
                  }
                  if (action === "merge" && mergesAtOnce) {
                    const asProposed = { comment: "", note: "", changeLine: changeSet.title, bumps: NO_CHANGED_BUMPS };
                    submission.submit(async () => {
                      await sendDecision("merge", review, asProposed, null, {
                        resubmitReason: t("reviews.decisions.resubmitReason"),
                        mergeReason: t("reviews.decisions.mergeReason"),
                      });
                      onChanged();
                    });
                    return;
                  }
                  setPending(pending === action ? null : action);
                }}
              >
                {t(ACTION_LABEL_KEYS[action])}
              </AppButton>
            ))}
          {more.length === 0 ? null : (
            <MenuButton
              align="right"
              sections={[{ id: "more", items: more }]}
              renderTrigger={(trigger) => (
                <AppButton {...trigger} size="sm" variant="ghost">
                  {t("reviews.decisions.more")}
                  <ChevronDownIcon className="h-4 w-4" aria-hidden="true" />
                </AppButton>
              )}
            />
          )}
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
      {submission.state.status === "failed" ? (
        <ErrorNotice error={submission.state.error} onRetry={onChanged} compact={true} />
      ) : null}
    </section>
  );
}
