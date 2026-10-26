import { useTranslation } from "react-i18next";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import { FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import type { UpdateWorkflowChoice } from "./importSetup";

/** The update Workflow under "Erweitert": the project's Workflows that read a source version. */
export default function UpdateWorkflowField({ choice }: { choice: UpdateWorkflowChoice }) {
  const { t } = useTranslation();
  if (choice.loaded.state.status !== "loaded") return <LoadStatus state={choice.loaded.state} loadingLabel={t("common.loading")} onRetry={choice.loaded.reload} />;
  if (choice.candidates.length === 0) return null;
  return (
    <Field label={t("sources.import.workflow")} hint={t("sources.import.workflowHint")}>
      {(control) => (
        <select {...control} className={FORM_SELECT_CLASS} value={choice.workflow ?? ""} onChange={(event) => { choice.choose(event.target.value); }}>
          {choice.candidates.map((workflow) => <option key={workflow.reference} value={workflow.reference}>{workflow.name}</option>)}
        </select>
      )}
    </Field>
  );
}
