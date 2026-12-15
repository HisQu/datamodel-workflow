import { useState } from "react";
import { useTranslation } from "react-i18next";
import { putVerdict, type ReadingRound, type StatementVerdict, type Verdict } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import TextArea from "../../../ui/forms/TextArea";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { labelMeaning, type LabelListNames } from "../../annotation";
import LabelChoice from "./LabelChoice";

interface PartReportProps {
  readonly round: ReadingRound;
  readonly item: number;
  readonly number: number;
  /** The part of the statement, by IRI: a mention or an attestation under its card. */
  readonly part: string;
  /** The person's report on it as it is now; `null` while they reported none. */
  readonly own: StatementVerdict | null;
  readonly errors: LabelListNames | null;
  /** The error types that apply to this part, in the list's order. */
  readonly offered: readonly string[];
  readonly onSaved: (verdict: StatementVerdict) => void;
}

/**
 * An error a reader reports on one part of a statement, where the marked words lie (the owner, 15 Dec: "why are M
 * thigns at entities not at their attestation"): one quiet control under the part, which opens the error types that
 * apply to it, one a row, and the comment. A part is never judged right or "cannot judge"; a report can be withdrawn.
 */
export default function PartReport({ round, item, number, part, own, errors, offered, onSaved }: PartReportProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [errorType, setErrorType] = useState("");
  const [comment, setComment] = useState("");
  const submission = useSubmission();
  const reported = own?.verdict === "refuse" ? own : null;
  const save = (verdict: Verdict) => {
    submission.submit(async () => {
      const refused = verdict === "refuse";
      onSaved(await putVerdict(round.roundId, item, { number, verdict, errorType: refused ? errorType : null, comment: refused ? comment : "", part }));
      setOpen(false);
    });
  };
  const needsComment = round.commentRequiredFor.includes(errorType);
  const busy = submission.state.status === "submitting";
  return (
    <div className="space-y-2 text-xs" onClick={(event) => { event.stopPropagation(); }}>
      {reported !== null ? (
        <p className="flex flex-wrap items-center gap-2">
          <span>{t("data.readingRounds.reportedError", { meaning: labelMeaning(errors, reported.errorType ?? "") })}</span>
          <AppButton size="xs" variant="secondary" disabled={busy} onClick={() => { save("accept"); }}>{t("data.readingRounds.withdrawReport")}</AppButton>
        </p>
      ) : !open ? (
        <AppButton size="xs" variant="ghost" onClick={() => { setOpen(true); }}>{t("data.readingRounds.reportError")}</AppButton>
      ) : (
        <>
          <LabelChoice legend={t("data.readingRounds.errorType")} labels={errors} keys={offered} chosen={errorType} onChoose={setErrorType} />
          <Field label={t(needsComment ? "data.readingRounds.commentNeeded" : "data.readingRounds.comment")}>
            {(control) => <TextArea {...control} className={FORM_CONTROL_CLASS} rows={2} value={comment} onChange={(event) => { setComment(event.target.value); }} />}
          </Field>
          <AppButton size="xs" variant="primary" disabled={errorType === "" || (needsComment && comment.trim() === "") || busy} onClick={() => { save("refuse"); }}>{t("common.settings.save")}</AppButton>
        </>
      )}
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} title={t("data.readingRounds.notSaved")} /> : null}
    </div>
  );
}
