import { useTranslation } from "react-i18next";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import Field from "../../../ui/forms/Field";
import { FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";

interface UpdateWorkflowFieldProps {
  workflows: readonly WorkflowSummary[];
  value: string | null;
  onChange: (reference: string) => void;
}

export default function UpdateWorkflowField({ workflows, value, onChange }: UpdateWorkflowFieldProps) {
  const { t } = useTranslation();
  return (
    <Field label={t("sources.import.workflow")} hint={t("sources.import.workflowHint")}>
      {(control) => (
        <select {...control} className={FORM_SELECT_CLASS} value={value ?? ""} onChange={(event) => { onChange(event.target.value); }}>
          {workflows.map((workflow) => <option key={workflow.reference} value={workflow.reference}>{workflow.name}</option>)}
        </select>
      )}
    </Field>
  );
}
