import React from "react";
import { useTranslation } from "react-i18next";
import { CQQuestion, DatamodelDraft } from "../../threads/types";

interface Props {
  questions?: CQQuestion[];
  unresolved?: string[];
  changes?: DatamodelDraft["cq_changes"];
}

export default function CQProposalDetails({ questions = [], unresolved = [], changes = [] }: Props) {
  const { t } = useTranslation();
  return <>
    <h4>{t("threads.proposedQuestions")}</h4>
    {questions.length ? <ol>{questions.map(question => <li key={question.id}>
      <strong>{question.question}</strong>{question.rationale && <p className="threads-hint">{question.rationale}</p>}
    </li>)}</ol> : <p className="threads-hint">{t("threads.noProposedQuestions")}</p>}
    {unresolved.length > 0 && <><h4>{t("threads.unresolved")}</h4>
      <ul>{unresolved.map((issue, index) => <li key={index}>{issue}</li>)}</ul></>}
    {Boolean(changes?.length) && <><h4>{t("threads.questionChanges")}</h4>
      <ul>{changes.map((change, index) => <li key={`${change.question_id}-${index}`}>
        <strong>{t(`threads.cqChange.${change.kind}`)}</strong> {change.current?.question || change.previous?.question || change.question_id}
        {change.rationale && <span className="threads-hint"> — {change.rationale}</span>}
      </li>)}</ul></>}
  </>;
}
