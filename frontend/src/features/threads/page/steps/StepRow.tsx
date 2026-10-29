import { useTranslation } from "react-i18next";
import type { StepPlan } from "../../../../api/content/stepPlans";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import type { ThreadStepPlan } from "../../../../api/threads/threadsApi";
import AppButton from "../../../../ui/buttons/AppButton";
import { classNames } from "../../../../ui/styles/classNames";
import { OptionalChip, StepNumber, StepStateChip } from "../../../workflows/graph/NodeControls";
import StepKindMark from "../../../workflows/graph/StepKindMark";
import { stepKindOfDefinition } from "../../../workflows/graph/stepKind";
import RunsWithCard from "../../llmChoice/RunsWithCard";
import PlannedInputsList from "../../stepPlans/PlannedInputsList";
import StepReadiness from "../../stepPlans/StepReadiness";
import type { StepInWorkflow } from "../currentStep/stepUses";
import { useThreadContext } from "../threadPageContext";
import { useRunDraft } from "../currentStep/useRunDraft";
import StepReads from "./StepReads";

interface StepRowProps {
  readonly stepKey: string;
  /** The step's number in its Workflow, as the graph numbers it; its place while the Workflow is unread. */
  readonly number: string;
  readonly step: StepInWorkflow | undefined;
  readonly state: StepProgressState | undefined;
  readonly plan: ThreadStepPlan | undefined;
  readonly plans: ReadonlyMap<string, StepPlan>;
  readonly bindings: string | null;
  readonly stepName: (stepKey: string) => string;
  /** Set when "Run to here" may run to this step: what it does. */
  readonly onRunTo: (() => void) | null;
  /** The steps a run to this step skips, as the button's title (PC-4). */
  readonly runToTitle?: string;
  /** Set for a step a run skipped: running it now is a rerun (PC-4), with the values typed in its row. */
  readonly onRun?: ((values: Readonly<Record<string, unknown>>) => void) | null;
  /** A run may not be requested now: one is being sent, or a turn runs. */
  readonly runBusy?: boolean;
  readonly busy: boolean;
}

const NO_CHANGE = () => undefined;

/**
 * A step that is not the current one, closed to one line (F100): its number, name and kind,
 * "Optional, on request" for a step someone starts, its state once it was due, and "Run to
 * here" where the Workflow can run to it. Opened, it shows what it reads and how its inputs
 * are filled, from module B's plan. Looking at one runs nothing.
 */
export default function StepRow({ stepKey, number, step, state, plan, plans, bindings, stepName, onRunTo, runToTitle, onRun = null, busy, runBusy = busy }: StepRowProps) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  // A skipped step runs with what is typed in its row, as the current step does (PC-3, PC-4).
  const draft = useRunDraft(threadId, onRun === null ? null : { stepKey, position: 0, state: "ready" }, overview.lastEntryNumber);
  const shownPlan = draft.plan ?? plan;
  const definitionKind = step?.step?.kind ?? null;
  const kind = definitionKind === null ? null : stepKindOfDefinition(definitionKind);
  const optional = step?.start === "on_request";
  return (
    <li className={classNames("pl-3", kind === null ? "" : `app-step-strip app-step-kind-${kind}`, optional ? "app-step-optional" : "")}>
      <details>
        <summary className="flex cursor-pointer flex-wrap items-center gap-x-2 gap-y-1 py-0.5 text-sm">
          <StepNumber number={number} />
          <span className="app-text">{stepName(stepKey)}</span>
          {definitionKind === null ? null : <StepKindMark kind={definitionKind} />}
          {optional ? <OptionalChip text={t("workflows.node.onRequest")} /> : null}
          {state === undefined || state === "not_due" ? null : <StepStateChip state={state} />}
          {onRun === null ? null : (
            <AppButton
              variant="secondary"
              size="xs"
              className="ml-auto"
              disabled={runBusy || draft.pending}
              onClick={(event) => {
                // The button sits in the summary: run, without opening the row.
                event.preventDefault();
                onRun(draft.values);
              }}
            >
              {t("threads.current.run")}
            </AppButton>
          )}
          {onRunTo === null ? null : (
            <AppButton
              variant="secondary"
              size="xs"
              className="ml-auto"
              title={runToTitle}
              disabled={busy}
              onClick={(event) => {
                // The button sits in the summary: run, without opening the row.
                event.preventDefault();
                onRunTo();
              }}
            >
              {t("threads.steps.runToHere")}
            </AppButton>
          )}
        </summary>
        <div className="mt-1 space-y-1.5 pb-1 pl-1">
          {step === undefined ? null : <StepReads reads={step.reads} bindings={bindings} />}
          {shownPlan === undefined ? null : (
            <>
              <RunsWithCard plan={shownPlan} />
              <PlannedInputsList prompt={shownPlan.prompt} inputs={shownPlan.inputs} stepName={stepName} values={onRun === null ? null : draft.values} onChange={onRun === null ? NO_CHANGE : draft.change} />
              <StepReadiness plan={shownPlan} plans={plans} stepName={stepName} values={null} onChange={NO_CHANGE} />
            </>
          )}
        </div>
      </details>
    </li>
  );
}
