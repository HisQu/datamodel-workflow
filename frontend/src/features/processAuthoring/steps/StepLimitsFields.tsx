import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { AgentStepDefinition } from "../../../api/content/authoring/stepDecoders";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";

type Limits = NonNullable<AgentStepDefinition["limits"]>;
type LimitName = keyof Limits;
const LIMIT_NAMES: readonly LimitName[] = ["timeout_seconds", "maximum_tool_rounds", "maximum_tool_runs"];
/** The least each limit may be (the server's StepLimits). */
const LEAST: Readonly<Record<LimitName, number>> = { timeout_seconds: 1, maximum_tool_rounds: 1, maximum_tool_runs: 0 };

/**
 * An agent step's own limits (threads.md T-3c gap list): its turn's time limit, its tool rounds and its tool runs.
 * All three empty: the installation's defaults apply (`limits: null`); the step holds limits only once all three are
 * whole numbers, as the server takes them, so no default is copied here. Anything between is incomplete, which the form
 * is told (`onIncomplete`), so it saves nothing other than what the fields show.
 */
export default function StepLimitsFields({
  step,
  onChange,
  onIncomplete,
}: {
  step: AgentStepDefinition;
  onChange: (step: AgentStepDefinition) => void;
  onIncomplete?: (incomplete: boolean) => void;
}) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState<Readonly<Record<LimitName, string>>>(() => {
    const limits = step.limits;
    return {
      timeout_seconds: limits === null ? "" : String(limits.timeout_seconds),
      maximum_tool_rounds: limits === null ? "" : String(limits.maximum_tool_rounds),
      maximum_tool_runs: limits === null ? "" : String(limits.maximum_tool_runs),
    };
  });
  const type = (name: LimitName, text: string) => {
    const next = { ...typed, [name]: text };
    setTyped(next);
    const values = LIMIT_NAMES.map((limit) => (/^\d+$/.test(next[limit]) ? Number(next[limit]) : null));
    const complete = values.every(
      (value, index) => value !== null && value >= LEAST[LIMIT_NAMES[index] ?? "timeout_seconds"],
    );
    const empty = LIMIT_NAMES.every((limit) => next[limit] === "");
    if (empty) onChange({ ...step, limits: null });
    else if (complete)
      onChange({
        ...step,
        limits: {
          timeout_seconds: values[0] ?? 0,
          maximum_tool_rounds: values[1] ?? 0,
          maximum_tool_runs: values[2] ?? 0,
        },
      });
    onIncomplete?.(!empty && !complete);
  };
  const partial =
    !LIMIT_NAMES.every((limit) => typed[limit] === "") &&
    !LIMIT_NAMES.every((limit) => /^\d+$/.test(typed[limit]) && Number(typed[limit]) >= LEAST[limit]);
  return (
    <FieldGroup legend={t("authoring.step.agent.limits")} className="space-y-1">
      {LIMIT_NAMES.map((name) => (
        <Field key={name} layout="inline" label={t(`authoring.step.agent.limitNames.${name}`)}>
          {(control) => (
            <input
              {...control}
              className={`${FORM_COMPACT_CONTROL_CLASS} w-32`}
              type="number"
              min={LEAST[name]}
              step={1}
              placeholder={t("authoring.step.parameter.useDefault")}
              value={typed[name]}
              onChange={(event) => {
                type(name, event.target.value);
              }}
            />
          )}
        </Field>
      ))}
      <p className={partial ? "app-status-text-warning text-xs" : "app-help-text text-xs"}>
        {t(partial ? "authoring.step.agent.limitsPartial" : "authoring.step.agent.limitsHint")}
      </p>
    </FieldGroup>
  );
}
