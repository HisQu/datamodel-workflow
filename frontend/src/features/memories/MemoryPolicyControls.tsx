import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { AGENT_MEMORY_POLICIES, readMemoryPolicy, setMemoryPolicy, type AgentMemoryPolicy } from "../../api/threads/memoriesApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import LoadStatus from "../../ui/feedback/LoadStatus";
import Field from "../../ui/forms/Field";
import { FORM_SELECT_CLASS } from "../../ui/styles/formStyles";

/**
 * What becomes of a project memory an agent saves: kept at once, held in its memory Thread
 * for a person who may approve, or not allowed (MEM-2). In the project's settings (ADR-0031
 * D5); each person sets the policy for their personal memories in their profile. Those who
 * may change it change it; everyone else reads it. Built provisionally, awaiting acceptance.
 */
export default function MemoryPolicyControls({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readMemoryPolicy(projectId, signal), [projectId]);
  const { state: policy, reload, refresh } = useLoad(load);
  const { state, submit } = useSubmission();
  if (policy.status !== "loaded") return <LoadStatus state={policy} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  const change = (value: AgentMemoryPolicy) => {
    submit(async () => {
      await setMemoryPolicy(projectId, value);
      refresh();
    });
  };

  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      {policy.value.mayChange ? (
        <Field layout="inline" label={t("memories.policy.project")} className="gap-1">
          {(control) => (
            <select {...control} className={`${FORM_SELECT_CLASS} w-48`} value={policy.value.project} disabled={state.status === "submitting"} onChange={(event) => { change(event.target.value as AgentMemoryPolicy); }}>
              {AGENT_MEMORY_POLICIES.map((value) => (
                <option key={value} value={value}>{t(`memories.policyValue.${value}`)}</option>
              ))}
            </select>
          )}
        </Field>
      ) : (
        <p className="flex items-center gap-1">
          <span>{t("memories.policy.project")}</span>
          <span className="font-semibold">{t(`memories.policyValue.${policy.value.project}`)}</span>
        </p>
      )}
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
    </div>
  );
}
