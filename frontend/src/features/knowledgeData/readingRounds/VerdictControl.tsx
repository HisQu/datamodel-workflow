import { useState } from "react";
import { useTranslation } from "react-i18next";
import { putVerdict, VERDICTS, type ReadingRound, type StatementVerdict, type Verdict } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import TextArea from "../../../ui/forms/TextArea";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";

interface VerdictControlProps {
  readonly round: ReadingRound;
  readonly item: number;
  readonly number: number;
  /** The person's own verdict on the statement as it is now; `null` while unjudged. */
  readonly own: StatementVerdict | null;
  /** The error types' names by key, from the round's label list. */
  readonly errorNames: ReadonlyMap<string, string>;
  /** What each error type means, as the label list describes it: shown under the chosen one. */
  readonly errorDescriptions: ReadonlyMap<string, string>;
  readonly onSaved: (verdict: StatementVerdict) => void;
}

/**
 * One annotator's verdict on one statement, under its card: accept saves at once; a refusal
 * names one of the round's error types; "cannot judge", and an error type the round marks,
 * need a comment. Shown to an annotator while the round is open. A save that failed keeps the choice and says it was
 * not saved, with "Try again" where trying again can help (not once the round is closed).
 */
export default function VerdictControl({ round, item, number, own, errorNames, errorDescriptions, onSaved }: VerdictControlProps) {
  const { t } = useTranslation();
  const [verdict, setVerdict] = useState<Verdict | null>(own?.verdict ?? null);
  const [errorType, setErrorType] = useState(own?.errorType ?? "");
  const [comment, setComment] = useState(own?.comment ?? "");
  const submission = useSubmission();
  const save = (chosen: Verdict) => {
    submission.submit(async () => {
      onSaved(await putVerdict(round.roundId, item, { number, verdict: chosen, errorType: chosen === "refuse" ? errorType : null, comment: chosen === "accept" ? "" : comment }));
    });
  };
  const choose = (chosen: Verdict) => {
    setVerdict(chosen);
    if (chosen === "accept") {
      setComment("");
      save(chosen);
    }
  };
  const needsComment = verdict === "cannot_judge" || (verdict === "refuse" && round.commentRequiredFor.includes(errorType));
  const complete = verdict !== null && (verdict !== "refuse" || errorType !== "") && (!needsComment || comment.trim() !== "");
  const saved = own !== null && own.verdict === verdict && (own.errorType ?? "") === (verdict === "refuse" ? errorType : "") && own.comment === comment;
  return (
    <div className="space-y-2 text-sm" onClick={(event) => { event.stopPropagation(); }}>
      <SegmentedControl label={t("data.readingRounds.verdict")} selected={verdict} onSelect={choose}
        options={VERDICTS.map((key) => ({ key, label: t(`data.readingRounds.verdicts.${key}`) }))} />
      {verdict === null || verdict === "accept" ? null : (
        <>
          {verdict === "refuse" ? (
            <Field label={t("data.readingRounds.errorType")} hint={errorDescriptions.get(errorType)}>
              {(control) => (
                <select {...control} className={FORM_CONTROL_CLASS} value={errorType} onChange={(event) => { setErrorType(event.target.value); }}>
                  <option value="" disabled>{t("data.readingRounds.chooseErrorType")}</option>
                  {[...errorNames].map(([key, name]) => <option key={key} value={key}>{name}</option>)}
                </select>
              )}
            </Field>
          ) : null}
          <Field label={t(needsComment ? "data.readingRounds.commentNeeded" : "data.readingRounds.comment")}>
            {(control) => <TextArea {...control} className={FORM_CONTROL_CLASS} rows={2} value={comment} onChange={(event) => { setComment(event.target.value); }} />}
          </Field>
          <AppButton size="xs" variant="primary" disabled={!complete || saved || submission.state.status === "submitting"} onClick={() => { save(verdict); }}>{t("common.settings.save")}</AppButton>
        </>
      )}
      {saved ? <p className="app-text-muted text-xs" role="status">{t("data.readingRounds.saved")}</p> : null}
      {submission.state.status === "failed" ? (
        <ErrorNotice error={submission.state.error} compact={true} title={t("data.readingRounds.notSaved")} onRetry={verdict === null ? undefined : () => { save(verdict); }} />
      ) : null}
    </div>
  );
}
