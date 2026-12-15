import { useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { putVerdict, VERDICTS, type ReadingRound, type StatementVerdict, type Verdict } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { scrollPaneOf } from "../../../shared/layout/scrollPane";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import TextArea from "../../../ui/forms/TextArea";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import type { LabelListNames } from "../../annotation";
import LabelChoice from "./LabelChoice";

interface VerdictControlProps {
  readonly round: ReadingRound;
  readonly item: number;
  readonly number: number;
  /** The person's own verdict on the statement as it is now; `null` while unjudged. */
  readonly own: StatementVerdict | null;
  /** The round's error types; `null` while the list loads or can't be read. */
  readonly errors: LabelListNames | null;
  /** The error types offered on this statement, in the list's order. */
  readonly offered: readonly string[];
  readonly onSaved: (verdict: StatementVerdict) => void;
  /** A part of the statement (a mention, an attestation), by IRI: an error is only reported on it, or withdrawn. */
  readonly part?: string;
}

/**
 * One annotator's verdict on one statement, under its card: accept saves at once; a refusal
 * chooses one of the round's error types by what it means; "cannot judge", and an error type the round marks,
 * need a comment. Shown to an annotator while the round is open. A save that failed keeps the choice and says it was
 * not saved, with "Try again" where trying again can help (not once the round is closed). A saved
 * error type folds to its own card, with one button to show the offered ones again; the fold keeps the reader at the
 * card they judged (the owner, 15 Dec), its end where it was on screen. On a part of the statement, where the marked
 * words lie (the owner, 15 Dec: "why are M thigns at entities not at their attestation"), one quiet button reports an
 * error instead of the three verdicts, and a reported one can be withdrawn.
 */
export default function VerdictControl({ round, item, number, own, errors, offered, onSaved, part }: VerdictControlProps) {
  const { t } = useTranslation();
  const [verdict, setVerdict] = useState<Verdict | null>(own?.verdict ?? null);
  const [errorType, setErrorType] = useState(own?.errorType ?? "");
  const [comment, setComment] = useState(own?.comment ?? "");
  const [changing, setChanging] = useState(false);
  const submission = useSubmission();
  const control = useRef<HTMLDivElement>(null);
  // Where the control ended on screen when it was saved, until the saved verdict has folded it.
  const endBefore = useRef<number | null>(null);
  const save = (chosen: Verdict) => {
    endBefore.current = control.current?.getBoundingClientRect().bottom ?? null;
    setChanging(false);
    submission.submit(async () => {
      onSaved(await putVerdict(round.roundId, item, { number, verdict: chosen, errorType: chosen === "refuse" ? errorType : null, comment: chosen === "accept" ? "" : comment, part: part ?? null }));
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
  useLayoutEffect(() => {
    const element = control.current, before = endBefore.current;
    if (!saved || element === null || before === null) return;
    endBefore.current = null;
    const moved = element.getBoundingClientRect().bottom - before;
    if (moved !== 0) (scrollPaneOf(element) ?? window).scrollBy({ top: moved });
  }, [saved]);
  return (
    <div ref={control} className="space-y-2 text-sm" onClick={(event) => { event.stopPropagation(); }}>
      {part === undefined ? (
        <SegmentedControl label={t("data.readingRounds.verdict")} selected={verdict} onSelect={choose}
          options={VERDICTS.map((key) => ({ key, label: t(`data.readingRounds.verdicts.${key}`) }))} />
      ) : verdict !== "refuse" ? <AppButton size="xs" variant="ghost" onClick={() => { setVerdict("refuse"); }}>{t("data.readingRounds.reportError")}</AppButton>
        : saved ? <AppButton size="xs" variant="secondary" onClick={() => { choose("accept"); }}>{t("data.readingRounds.withdrawReport")}</AppButton> : null}
      {verdict === null || verdict === "accept" ? null : (
        <>
          {verdict === "refuse" ? (
            <>
              <LabelChoice legend={t("data.readingRounds.errorType")} labels={errors} keys={saved && !changing ? [errorType] : offered} chosen={errorType} onChoose={setErrorType} />
              {saved && !changing ? <AppButton size="xs" variant="secondary" onClick={() => { setChanging(true); }}>{t("data.readingRounds.changeErrorType")}</AppButton> : null}
            </>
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
