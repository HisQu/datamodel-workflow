import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { itemIdOf } from "../../../api/content/processDefinitions";
import { listWorkflows } from "../../../api/content/workflowsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import Field from "../../../ui/forms/Field";
import OptionLabel from "../../../ui/forms/OptionLabel";
import ReasonField from "../../../ui/forms/ReasonField";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { NO_REPLACEMENT, retirable, retired, withBaseLifecycle } from "../model/workflowRetirement";

interface RetireFieldsProps {
  projectId: string;
  /** The project's own Workflow the draft changes. */
  itemId: string;
  base: WorkflowContent;
  draft: WorkflowContent;
  onChange: (draft: WorkflowContent) => void;
}

/**
 * Retire the Workflow (#251, PG-6): it starts no new work, work already running finishes, and
 * its page points to what replaces it, one of the project's own Workflows, or says nothing does.
 * The save is reviewed like every change (`retirementSaves`). Only a project's own active or
 * deprecated Workflow is retired here.
 */
export default function RetireFields({ projectId, itemId, base, draft, onChange }: RetireFieldsProps) {
  const { t } = useTranslation();
  const lifecycle = draft.lifecycle?.state === "retired" ? draft.lifecycle : null;
  const load = useCallback((signal: AbortSignal) => listWorkflows(projectId, null, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (!retirable(base)) return null;
  // The project's own Workflows: its page links a replacement it holds (Sol P2-3).
  const others =
    state.status === "loaded"
      ? state.value.workflows.filter((workflow) => workflow.library === null && itemIdOf(workflow.reference) !== itemId)
      : [];
  return (
    <div className="space-y-2">
      <OptionLabel>
        <input
          type="checkbox"
          checked={lifecycle !== null}
          onChange={(event) => {
            onChange(event.target.checked ? retired(draft, null, "") : withBaseLifecycle(base, draft));
          }}
        />
        {t("workflows.edit.retire.label")}
      </OptionLabel>
      {lifecycle === null ? null : (
        <>
          <LoadStatus state={state} loadingLabel={t("workflows.view.loading")} onRetry={reload} compact />
          <Field label={t("workflows.edit.retire.replacement")}>
            {(control) => (
              <select
                {...control}
                className={FORM_CONTROL_CLASS}
                value={lifecycle.replaced_by ?? ""}
                onChange={(event) => {
                  onChange(
                    retired(draft, event.target.value === "" ? null : event.target.value, lifecycle.reason ?? ""),
                  );
                }}
              >
                <option value="">{t("workflows.edit.retire.choose")}</option>
                {others.map((workflow) => (
                  <option key={workflow.reference} value={itemIdOf(workflow.reference)}>
                    {workflow.name}
                  </option>
                ))}
                <option value={NO_REPLACEMENT}>{t("workflows.edit.retire.none")}</option>
              </select>
            )}
          </Field>
          <ReasonField
            value={lifecycle.reason ?? ""}
            onChange={(reason) => {
              onChange(retired(draft, lifecycle.replaced_by ?? null, reason));
            }}
          />
        </>
      )}
    </div>
  );
}
