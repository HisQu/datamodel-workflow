import { useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { putVerdict, VERDICTS, type ReadingRound, type StatementVerdict, type Verdict } from "../../../api/knowledgeData/readingRoundsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import Field from "../../../ui/forms/Field";
import TextArea from "../../../ui/forms/TextArea";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { labelMeaning, type LabelListNames } from "../../annotation";
import { showCard } from "./cardInView";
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
  /** A part of the statement (a mention, an attestation), by IRI, and the words it marks: an error is only reported on
   * it, or withdrawn. */
  readonly part?: { readonly iri: string; readonly words: string };
}

/**
 * One annotator's verdict on one statement, under its card: accept saves at once; a refusal
 * chooses one of the round's error types by what it means; "cannot judge", and an error type the round marks,
 * need a comment. Shown to an annotator while the round is open. A save that failed keeps the choice and says it was
 * not saved, with "Try again" where trying again can help (not once the round is closed). A saved
 * refusal or "cannot judge" folds to one line, with Change. Opening the choice and saving keep
 * the card in view below the sticky text (the owner, 15 Dec: the reader stays at the card they judged). On a part of the statement, where the marked
 * words lie (the owner, 15 Dec: "why are M thigns at entities not at their attestation"), one button reports an error
 * instead of the three verdicts, under a heading quoting the words, with Cancel; a saved report folds to one line, so it
 * reads as no verdict on the card, and can be changed or withdrawn.
 */
export default function VerdictControl({ round, item, number, own, errors, offered, onSaved, part }: VerdictControlProps) {
  const { t } = useTranslation();
  const [verdict, setVerdict] = useState<Verdict | null>(own?.verdict ?? null);
  const [errorType, setErrorType] = useState(own?.errorType ?? "");
  const [comment, setComment] = useState(own?.comment ?? "");
  const [changing, setChanging] = useState(false);
  const submission = useSubmission();
  const control = useRef<HTMLDivElement>(null);
  // What the reader just did that moves the card: opened the choice, or saved (once the saved verdict has folded it).
  const follow = useRef<"open" | "save" | null>(null);
  const save = (chosen: Verdict) => {
    follow.current = "save";
    setChanging(false);
    submission.submit(async () => {
      onSaved(await putVerdict(round.roundId, item, { number, verdict: chosen, errorType: chosen === "refuse" ? errorType : null, comment: chosen === "accept" ? "" : comment, part: part?.iri ?? null }));
    });
  };
  const choose = (chosen: Verdict) => {
    follow.current = "open";
    setVerdict(chosen);
    if (chosen === "accept") {
      setComment("");
      save(chosen);
    }
  };
  const needsComment = verdict === "cannot_judge" || (verdict === "refuse" && round.commentRequiredFor.includes(errorType));
  const complete = verdict !== null && (verdict !== "refuse" || errorType !== "") && (!needsComment || comment.trim() !== "");
  const saved = own !== null && own.verdict === verdict && (own.errorType ?? "") === (verdict === "refuse" ? errorType : "") && own.comment === comment;
  // A saved refusal or "cannot judge" folds to one line, so a tall card's verdict and its saving stay in view.
  const folded = saved && verdict !== "accept" && !changing;
  const what = verdict === "refuse" ? labelMeaning(errors, errorType) : comment;
  const cancel = () => { setChanging(false); setVerdict(own?.verdict ?? null); setErrorType(own?.errorType ?? ""); setComment(own?.comment ?? ""); };
  const reports = part !== undefined;
  useLayoutEffect(() => {
    const element = control.current;
    if (element === null || follow.current === null || (follow.current === "save" && !saved)) return;
    showCard(element, follow.current === "save" ? "save" : reports ? "report" : "open");
    follow.current = null;
  }, [verdict, saved, changing, reports]);
  return (
    <div ref={control} className="space-y-2 text-sm" onClick={(event) => { event.stopPropagation(); }}>
      {part === undefined ? (
        <SegmentedControl label={t("data.readingRounds.verdict")} selected={verdict} onSelect={choose}
          options={VERDICTS.map((key) => ({ key, label: t(`data.readingRounds.verdicts.${key}`) }))} />
      ) : verdict !== "refuse" ? <AppButton size="xs" variant="secondary" onClick={() => { follow.current = "open"; setVerdict("refuse"); }}>{t("data.readingRounds.reportError")}</AppButton>
        : folded ? null : (
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-medium">{t("data.readingRounds.reportOn", { words: part.words })}</p>
            <AppButton size="xs" variant="ghost" className="ml-auto" onClick={cancel}>{t("common.cancel")}</AppButton>
          </div>
        )}
      {folded ? (
        <p className="flex flex-wrap items-center gap-2 text-xs" role="status">
          <span>{part === undefined ? what : t("data.readingRounds.reported", { error: what })}</span>
          {part === undefined ? <span className="app-text-muted">{t("data.readingRounds.saved")}</span> : null}
          <AppButton size="xs" variant="ghost" onClick={() => { follow.current = "open"; setChanging(true); }}>{t("data.readingRounds.changeReport")}</AppButton>
          {part === undefined ? null : <AppButton size="xs" variant="ghost" onClick={() => { choose("accept"); }}>{t("data.readingRounds.withdrawReport")}</AppButton>}
        </p>
      ) : null}
      {verdict === null || verdict === "accept" || folded ? null : (
        <>
          {verdict === "refuse" ? (
            <LabelChoice legend={t("data.readingRounds.errorType")} labels={errors} keys={offered} chosen={errorType} onChoose={setErrorType} />
          ) : null}
          <Field label={t(needsComment ? "data.readingRounds.commentNeeded" : "data.readingRounds.comment")}>
            {(control) => <TextArea {...control} className={FORM_CONTROL_CLASS} rows={2} value={comment} onChange={(event) => { setComment(event.target.value); }} />}
          </Field>
          <AppButton size="xs" variant="primary" disabled={!complete || saved || submission.state.status === "submitting"} onClick={() => { save(verdict); }}>{t("common.settings.save")}</AppButton>
        </>
      )}
      {saved && !folded ? <p className="app-text-muted text-xs" role="status">{t("data.readingRounds.saved")}</p> : null}
      {submission.state.status === "failed" ? (
        <ErrorNotice error={submission.state.error} compact={true} title={t("data.readingRounds.notSaved")} onRetry={verdict === null ? undefined : () => { save(verdict); }} />
      ) : null}
    </div>
  );
}
