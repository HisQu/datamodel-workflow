import { useTranslation } from "react-i18next";
import { AGENT_MEMORY_POLICIES, setMemoryPolicy, type AgentMemoryPolicy, type MemoryPolicy, type MemoryScope } from "../../api/threads/memoriesApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import Field from "../../ui/forms/Field";
import { FORM_SELECT_CLASS } from "../../ui/styles/formStyles";

/**
 * What becomes of a memory an agent saves, per scope: kept at once, held for a person, or
 * not allowed (MEM-2). Project administrators change it; everyone else reads it. Built
 * provisionally, awaiting acceptance.
 */
export default function MemoryPolicyControls({ projectId, policy, onChanged }: { projectId: string; policy: MemoryPolicy; onChanged: () => void }) {
  const { t } = useTranslation();
  const { state, submit } = useSubmission();
  const change = (scope: MemoryScope, value: AgentMemoryPolicy) => {
    submit(async () => {
      await setMemoryPolicy(projectId, scope === "personal" ? value : policy.personal, scope === "project" ? value : policy.project);
      onChanged();
    });
  };
  const scopes: readonly MemoryScope[] = ["project", "personal"];

  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      {scopes.map((scope) =>
        policy.mayChange ? (
          <Field key={scope} layout="inline" label={t(`memories.policy.${scope}`)} className="gap-1">
            {(control) => (
              <select {...control} className={`${FORM_SELECT_CLASS} w-48`} value={policy[scope]} disabled={state.status === "submitting"} onChange={(event) => { change(scope, event.target.value as AgentMemoryPolicy); }}>
                {AGENT_MEMORY_POLICIES.map((value) => (
                  <option key={value} value={value}>{t(`memories.policyValue.${value}`)}</option>
                ))}
              </select>
            )}
          </Field>
        ) : (
          <p key={scope} className="flex items-center gap-1">
            <span>{t(`memories.policy.${scope}`)}</span>
            <span className="font-semibold">{t(`memories.policyValue.${policy[scope]}`)}</span>
          </p>
        ),
      )}
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
    </div>
  );
}
