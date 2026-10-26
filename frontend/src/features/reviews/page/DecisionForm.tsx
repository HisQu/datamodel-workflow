import { useState, type Dispatch } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import { decideOnReview, mergeReview, resubmitChangeSet } from "../../../api/content/reviewsApi";
import type { SubmissionHandle } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { VERSION_BUMPS, actionReady, commentRequired, type DecisionAction, type DecisionInput } from "../state/decisionRules";
import type { ReviewPageEvent, ReviewPageState } from "../state/reviewPageState";
import { ACTION_LABEL_KEYS } from "./decisionLabels";
import OptionLabel from "../../../ui/forms/OptionLabel";

/**
 * The comment for one decision, and for a merge with open findings the acknowledgement and
 * its note, recorded with the merge (R-3). Sends exactly the head shown (R-1).
 */
export default function DecisionForm({
  action,
  review,
  state,
  dispatch,
  submission,
  unmarked,
  prefill,
  onCancel,
  onSent,
}: {
  action: DecisionAction;
  review: Review;
  state: ReviewPageState;
  dispatch: Dispatch<ReviewPageEvent>;
  submission: SubmissionHandle;
  /** For an approval: how many of the caller's units have no OK mark (CU-5). */
  unmarked: number;
  /** For request changes: the caller's "needs change" notes, to start the comment. */
  prefill: string;
  onCancel: () => void;
  onSent: () => void;
}) {
  const { t } = useTranslation();
  const [input, setInput] = useState<DecisionInput>({
    comment: action === "request_changes" ? prefill : "",
    note: "",
    releaseNote: "",
    versionBump: null,
  });
  const needsNote = action === "merge" && review.openFindings.needsAcknowledgement;
  const busy = submission.state.status === "submitting";
  const send = () => {
    submission.submit(async () => {
      await sendDecision(action, review, input, { resubmitReason: t("reviews.decisions.resubmitReason") });
      onSent();
    });
  };

  const comment = (
    <textarea
      className={FORM_COMPACT_CONTROL_CLASS}
      rows={2}
      autoFocus={!needsNote}
      required={commentRequired(action)}
      value={input.comment}
      aria-label={t(`reviews.decisions.commentFor.${action}`)}
      placeholder={t(`reviews.decisions.commentFor.${action}`)}
      onChange={(event) => {
        setInput({ ...input, comment: event.target.value });
      }}
    />
  );

  return (
    <form
      className="space-y-2 border-t border-[var(--app-border)] pt-2"
      onSubmit={(event) => {
        event.preventDefault();
        send();
      }}
    >
      {needsNote ? null : comment}
      {needsNote ? (
        <>
          <OptionLabel align="start">
            <input
              type="checkbox"
              checked={state.acknowledged}
              onChange={(event) => {
                dispatch({ type: "acknowledgementChanged", acknowledged: event.target.checked });
              }}
            />
            <span>{t("reviews.merge.acknowledge")}</span>
          </OptionLabel>
          <input
            className={FORM_COMPACT_CONTROL_CLASS}
            autoFocus={true}
            value={input.note}
            aria-label={t("reviews.merge.note")}
            placeholder={t("reviews.merge.note")}
            onChange={(event) => {
              setInput({ ...input, note: event.target.value });
            }}
          />
        </>
      ) : null}
      {needsNote ? comment : null}
      {action === "approve" && unmarked > 0 ? <p className="app-status-text-warning text-sm">{t("reviews.curation.decide.unmarked", { count: unmarked })}</p> : null}
      {action === "merge" ? (
        <div className="flex flex-wrap items-center gap-2">
          <input
            className={`${FORM_COMPACT_CONTROL_CLASS} min-w-0 flex-1`}
            value={input.releaseNote}
            maxLength={2000}
            aria-label={t("reviews.curation.decide.releaseNote")}
            placeholder={t("reviews.curation.decide.releaseNote")}
            onChange={(event) => {
              setInput({ ...input, releaseNote: event.target.value });
            }}
          />
          <select
            className={FORM_SELECT_CLASS}
            aria-label={t("reviews.curation.decide.versionBump")}
            value={input.versionBump ?? ""}
            onChange={(event) => {
              const bump = VERSION_BUMPS.find((value) => value === event.target.value) ?? null;
              setInput({ ...input, versionBump: bump });
            }}
          >
            <option value="">{t("reviews.curation.decide.noVersionBump")}</option>
            {VERSION_BUMPS.map((bump) => (
              <option key={bump} value={bump}>
                {t(`reviews.curation.decide.bumps.${bump}`)}
              </option>
            ))}
          </select>
        </div>
      ) : null}
      <div className="flex justify-end gap-2">
        <AppButton size="sm" variant="ghost" onClick={onCancel}>
          {t("common.cancel")}
        </AppButton>
        <AppButton type="submit" size="sm" variant={action === "scrap" ? "danger" : "primary"} disabled={busy || !actionReady(action, review, state, input)}>
          {t(ACTION_LABEL_KEYS[action])}
        </AppButton>
      </div>
    </form>
  );
}

/** The request each action sends, on the head the caller saw. */
function sendDecision(
  action: DecisionAction,
  review: Review,
  input: DecisionInput,
  defaults: { readonly resubmitReason: string },
): Promise<unknown> {
  const changeSetId = review.changeSet.changeSetId;
  const comment = input.comment.trim();
  switch (action) {
    case "merge":
      return mergeReview(changeSetId, {
        reviewedHead: review.head,
        // The curator's own reason, required (FR-VERSION-3); never a default that states who approved.
        reason: comment,
        acknowledgement: review.openFindings.needsAcknowledgement
          ? { checkRunId: review.checks?.checkRunId ?? null, conflictCheckId: review.conflictCheck?.conflictCheckId ?? null, note: input.note.trim() }
          : null,
        releaseNote: input.releaseNote.trim(),
        versionBump: input.versionBump,
      });
    case "resubmit":
      return resubmitChangeSet(changeSetId, comment || defaults.resubmitReason);
    case "approve":
    case "request_changes":
    case "scrap":
      return decideOnReview(changeSetId, { kind: action, reviewedHead: review.head, comment });
  }
}
