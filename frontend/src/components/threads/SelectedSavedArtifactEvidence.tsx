import React from "react";
import { useTranslation } from "react-i18next";
import { SelectedArtifactInput } from "../../threads/types";

export default function SelectedSavedArtifactEvidence({ artifacts }: { artifacts: SelectedArtifactInput[] }) {
  const { t, i18n } = useTranslation();
  return <div className="threads-cq-evidence">
    <p><strong>{t("threads.savedInputs")}</strong></p>
    <ol>{artifacts.map(item => {
      const date = item.origin.created_at ? new Date(item.origin.created_at) : null;
      return <li key={item.alias}>
        {t("threads.recipeSavedInputAlias", { alias: item.alias })} ·
        {" "}{t(`threads.recipePort.${item.kind}`, { defaultValue: item.kind })} ·
        {" "}{item.origin.stage_id}
        {item.origin.draft_revision != null &&
          ` · ${t("threads.revision", { revision: item.origin.draft_revision })}`}
        {date && !Number.isNaN(date.getTime()) && ` · ${date.toLocaleDateString(i18n.language)}`}
        <details><summary>{t("threads.workflowExactReference")}</summary>
          <code className="break-all">{JSON.stringify(item.origin)}</code>
        </details>
      </li>;
    })}</ol>
  </div>;
}
