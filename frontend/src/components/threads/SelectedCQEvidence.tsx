import React from "react";
import { useTranslation } from "react-i18next";
import { SelectedCQBinding, SelectedCQPreview } from "../../threads/types";

interface Props { selection: SelectedCQBinding | SelectedCQPreview }

export default function SelectedCQEvidence({ selection }: Props) {
  const { t } = useTranslation();
  const proposal = "proposal" in selection ? selection.proposal : selection;
  return <div className="threads-cq-evidence">
    <p><strong>{t("threads.cqFrozenSelection")}</strong> {selection.decision_item_id}</p>
    <ol>{(proposal.questions ?? []).map(question => <li key={question.id}>
      <strong>{question.id}</strong> {question.question}{question.scope && <span> · {question.scope}</span>}
    </li>)}</ol>
    {(proposal.unresolved ?? []).length > 0 && <p className="threads-hint">
      {t("threads.unresolved")}: {proposal.unresolved?.join(" · ")}</p>}
    <details><summary>{t("threads.cqProvenance")}</summary><p>{selection.result_sha256}</p></details>
  </div>;
}
