import { useTranslation } from "react-i18next";
import type { PlannedInput, PreparedWorkflow, StepPlan } from "../../../../api/content/stepPlans";
import ErrorNotice from "../../../../errors/ErrorNotice";
import Chip from "../../../../ui/feedback/Chip";
import type { ChipTone } from "../../../../ui/styles/chipStyles";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import PlannedInputsList, { type GivenValues } from "../../stepPlans/PlannedInputsList";
import { namesText } from "../../stepPlans/planText";
import StepReadiness from "../../stepPlans/StepReadiness";
import StepKindMark from "../../../workflows/graph/StepKindMark";
import { StartStepRoute } from "../../llmChoice/StartRoutes";
import type { PreparedStartState } from "./usePreparedStart";

interface StartPlanProps {
  state: PreparedStartState;
  values: GivenValues;
  onValuesChange: (values: GivenValues) => void;
  disabled: boolean;
}

/**
 * The picked Workflow's steps before the start (Johannes, 27 Oct, point 8; ADR-0032 D7, built
 * provisionally): for each step, whether it can run, which step fills which input when it
 * runs, the defaults that fill the rest, and what the start asks for on behalf of the steps
 * waited for. The person fills each value once, at the step that takes it; a later step that
 * needs it names that step's field instead of a second editor (OW-04). The server decides
 * all of it; this view renders it.
 */
export default function StartPlan({ state, values, onValuesChange, disabled }: StartPlanProps) {
  const { t } = useTranslation();
  if (state.status === "idle") return null;
  if (state.status === "failed") return <ErrorNotice error={state.error} compact={true} />;
  const prepared = state.status === "loaded" ? state.value : state.previous;
  if (prepared === null) return <p className={FORM_HELP_TEXT_CLASS}>{t("threads.prepare.run.preparing")}</p>;
  const plans = new Map(prepared.steps.map((plan) => [plan.stepKey, plan]));
  const stepName = (key: string) => plans.get(key)?.name ?? key;
  const keyOf = valueKeys(prepared);
  return (
    <section className="space-y-2" aria-label={t("threads.plan.steps")}>
      <p className={FORM_HELP_TEXT_CLASS}>{t("threads.plan.stepsHint")}</p>
      <ol className="space-y-2">
        {prepared.steps.map((plan, index) => (
          <li key={plan.stepKey} className="app-card space-y-1.5 p-2">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="font-semibold">{index + 1}. {plan.name}</span>
              <StepKindMark kind={plan.stepKind} />
              <ReadinessChip plan={plan} stepName={stepName} />
            </div>
            <StartStepRoute plan={plan} />
            <PlannedInputsList
              prompt={plan.prompt}
              inputs={plan.inputs}
              stepName={stepName}
              values={disabled ? null : values}
              onChange={onValuesChange}
              keyOf={(input) => keyOf(plan.stepKey, input)}
            />
            <StepReadiness plan={plan} plans={plans} stepName={stepName} values={null} onChange={onValuesChange} asked="reference" />
          </li>
        ))}
      </ol>
    </section>
  );
}

const READINESS_TONE: Readonly<Record<"ready" | "waits" | "needs", ChipTone>> = { ready: "success", waits: "info", needs: "warning" };

function ReadinessChip({ plan, stepName }: { plan: StepPlan; stepName: (key: string) => string }) {
  const { t } = useTranslation();
  const state = plan.reasons.length > 0 ? "needs" : plan.waitsFor.length > 0 ? "waits" : "ready";
  const text =
    state === "ready"
      ? t("threads.plan.ready")
      : state === "waits"
        ? t("threads.plan.waitsFor", { steps: namesText(plan.waitsFor.map(stepName), t) })
        : t("threads.plan.needs", { inputs: plan.reasons.map((reason) => plan.inputs.find((input) => input.name === reason.input)?.label ?? reason.input ?? "").join(", ") });
  return <Chip tone={READINESS_TONE[state]} size="compact">{text}</Chip>;
}

/**
 * The key a start sends a step input's value under: the Workflow's exposed input that fills
 * it, by name, else its destination `<step key>.<input>` (the start-preparation contract).
 */
function valueKeys(prepared: PreparedWorkflow): (stepKey: string, input: PlannedInput) => string {
  const exposed = new Map(prepared.inputs.map((input) => [input.destination, input.name]));
  return (stepKey, input) => {
    const destination = `${stepKey}.${input.name}`;
    return exposed.get(destination) ?? destination;
  };
}
