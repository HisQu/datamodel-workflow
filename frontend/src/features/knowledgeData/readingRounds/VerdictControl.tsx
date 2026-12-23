import { useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  putVerdict,
  VERDICTS,
  type ReadingRound,
  type StatementVerdict,
  type Verdict,
} from "../../../api/knowledgeData/readingRoundsApi";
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
  /** A mention the statement holds, by IRI, judged on its own; without, the statement. */
  readonly part?: string;
  /** The verdicts offered: all three, or right and wrong (a mention). */
  readonly verdicts?: readonly Verdict[];
  /** What it judges, named before the choice ("Entität", "Erwähnung „…“"); without, "Verdict". */
  readonly label?: string;
  /** The statement keys whose marks the pinned text keeps in view while it is judged; without, the card's. */
  readonly marks?: readonly string[];
}

/**
 * One annotator's verdict on one unit, an entity, a mention or a claim, on its card: accept saves at once; a refusal
 * chooses one of the error types offered by what it means; "cannot judge", and an error type the round marks, need a
 * comment. Shown to an annotator while the round is open. A save that failed keeps the choice and says it was not
 * saved, with "Try again" where trying again can help (not once the round is closed). A saved refusal or "cannot
 * judge" folds to one line, with Change. Opening the choice and saving keep it in view below the sticky text (the
 * owner, 15 Dec: the reader stays at the card they judged).
 */
export default function VerdictControl({
  round,
  item,
  number,
  own,
  errors,
  offered,
  onSaved,
  part,
  verdicts = VERDICTS,
  label,
  marks,
}: VerdictControlProps) {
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
      onSaved(
        await putVerdict(round.roundId, item, {
          number,
          verdict: chosen,
          errorType: chosen === "refuse" ? errorType : null,
          comment: chosen === "accept" ? "" : comment,
          part: part ?? null,
        }),
      );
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
  const needsComment =
    verdict === "cannot_judge" || (verdict === "refuse" && round.commentRequiredFor.includes(errorType));
  const complete =
    verdict !== null && (verdict !== "refuse" || errorType !== "") && (!needsComment || comment.trim() !== "");
  const saved =
    own !== null &&
    own.verdict === verdict &&
    (own.errorType ?? "") === (verdict === "refuse" ? errorType : "") &&
    own.comment === comment;
  // A saved refusal or "cannot judge" folds to one line, so a tall card's verdict and its saving stay in view.
  const folded = saved && verdict !== "accept" && !changing;
  const what = verdict === "refuse" ? labelMeaning(errors, errorType) : comment;
  const shown = marks?.join(" ");
  useLayoutEffect(() => {
    const element = control.current;
    if (element === null || follow.current === null || (follow.current === "save" && !saved)) return;
    showCard(element, follow.current, shown?.split(" "));
    follow.current = null;
  }, [verdict, saved, changing, shown]);
  return (
    <div
      ref={control}
      className="space-y-2 text-sm"
      onClick={(event) => {
        event.stopPropagation();
      }}
    >
      {folded ? (
        <p className="flex flex-wrap items-center gap-2 text-xs" role="status">
          {label === undefined ? null : <span className="app-text-muted">{label}</span>}
          <span>
            {t(`data.readingRounds.verdicts.${verdict}`)}: {what}
          </span>
          <span className="app-text-muted">{t("data.readingRounds.saved")}</span>
          <AppButton
            size="xs"
            variant="ghost"
            onClick={() => {
              follow.current = "open";
              setChanging(true);
            }}
          >
            {t("data.readingRounds.change")}
          </AppButton>
        </p>
      ) : (
        <SegmentedControl
          label={label ?? t("data.readingRounds.verdict")}
          selected={verdict}
          onSelect={choose}
          options={verdicts.map((key) => ({ key, label: t(`data.readingRounds.verdicts.${key}`) }))}
        />
      )}
      {verdict === null || verdict === "accept" || folded ? null : (
        <>
          {verdict === "refuse" ? (
            <LabelChoice
              legend={t("data.readingRounds.errorType")}
              labels={errors}
              keys={offered}
              chosen={errorType}
              onChoose={setErrorType}
            />
          ) : null}
          <Field label={t(needsComment ? "data.readingRounds.commentNeeded" : "data.readingRounds.comment")}>
            {(control) => (
              <TextArea
                {...control}
                className={FORM_CONTROL_CLASS}
                rows={2}
                value={comment}
                onChange={(event) => {
                  setComment(event.target.value);
                }}
              />
            )}
          </Field>
          <AppButton
            size="xs"
            variant="primary"
            disabled={!complete || saved || submission.state.status === "submitting"}
            onClick={() => {
              save(verdict);
            }}
          >
            {t("common.settings.save")}
          </AppButton>
        </>
      )}
      {saved && !folded ? (
        <p className="app-text-muted text-xs" role="status">
          {t("data.readingRounds.saved")}
        </p>
      ) : null}
      {submission.state.status === "failed" ? (
        <ErrorNotice
          error={submission.state.error}
          compact={true}
          title={t("data.readingRounds.notSaved")}
          onRetry={
            verdict === null
              ? undefined
              : () => {
                  save(verdict);
                }
          }
        />
      ) : null}
    </div>
  );
}
