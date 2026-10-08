import React, { useId } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../ui/AppButton";
import { FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import ReviewedSelectTable, { SelectDecision, validSelectDecision } from "./ReviewedSelectTable";

export interface AskDecision { answer: "" | "true" | "false"; revision: string }

interface Props {
  inputId: string;
  kind: "ASK" | "SELECT" | "unsupported";
  variables: string[];
  ask: AskDecision;
  select: SelectDecision;
  onAsk: (value: AskDecision) => void;
  onSelect: (value: SelectDecision) => void;
}

export function reviewId(): string {
  return `review_${crypto.randomUUID().replace(/-/g, "")}`;
}

export default function ReviewedQuestionInput({ inputId, kind, variables, ask, select, onAsk, onSelect }: Props) {
  const { t } = useTranslation();
  const answerId = `${useId()}-ask-${inputId}`;
  if (kind === "unsupported") return <p className="threads-error">{t("threads.unsupportedQuery")}</p>;
  const ready = kind === "ASK" ? Boolean(ask.answer) : validSelectDecision(select, variables, false);
  const reviewed = kind === "ASK" ? Boolean(ask.revision) : Boolean(select.revision);
  return <div className="threads-question-review">
    {kind === "ASK" ? <>
      <label className={FORM_LABEL_CLASS} htmlFor={answerId}>{t("threads.reviewedAnswer")}</label>
      <select id={answerId} className={FORM_SELECT_CLASS} value={ask.answer}
        onChange={event => onAsk({ answer: event.target.value as AskDecision["answer"], revision: "" })}>
        <option value="">{t("threads.chooseAnswer")}</option>
        <option value="true">{t("threads.answerTrue")}</option>
        <option value="false">{t("threads.answerFalse")}</option>
      </select>
    </> : <ReviewedSelectTable questionId={inputId} suggestedVariables={variables}
      decision={select} onChange={onSelect} />}
    {reviewed ? <span className="threads-notice">{t("threads.answerReviewed")}</span> :
      <AppButton size="sm" disabled={!ready} onClick={() => kind === "ASK" ?
        onAsk({ ...ask, revision: reviewId() }) : onSelect({ ...select, revision: reviewId() })}>
        {t("threads.confirmReviewedAnswer")}</AppButton>}
  </div>;
}
