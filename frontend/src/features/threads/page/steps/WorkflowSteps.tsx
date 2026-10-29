import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { WorkflowListing } from "../../../../api/content/workflowsApi";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import type { MadeOutput } from "../../../../api/threads/workflowSwitchApi";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { appPaths } from "../../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import Chip from "../../../../ui/feedback/Chip";
import { stepKindOfDefinition } from "../../../workflows/graph/stepKind";
import { useThreadContext } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import type { ProducerProgress } from "../../stepPlans/StepReadiness";
import { RunAgainMenu } from "../currentStep/ChangeStepMenu";
import CurrentStep from "../currentStep/CurrentStep";
import { mayRunStep } from "../currentStep/stepRunPermission";
import type { StepFocusView } from "../currentStep/useStepFocus";
import { useRunDraft } from "../currentStep/useRunDraft";
import OutputsSoFar from "../switch/OutputsSoFar";
import { useSwitchOptions } from "../switch/useWorkflowSwitch";
import WorkflowSwitch from "../switch/WorkflowSwitch";
import { NO_REACH, runReach } from "./runReach";
import StepRow from "./StepRow";

interface WorkflowStepsProps {
  readonly focus: StepFocusView;
  readonly progress: Readonly<Record<string, StepProgressState>>;
  /** The step the host runs the Workflow to, from the server; `null` when no run to a step goes on. */
  readonly runTo: string | null;
  readonly runner: StepRunner;
  /** The content version's Workflows, which a switch offers (F126); `null` while they load. */
  readonly listing: WorkflowListing | null;
  /** The log's last entry, live: a switch appends on it. */
  readonly lastEntryNumber: number;
}

/**
 * The Thread's Workflow as its steps, like a notebook (Johannes, 28 Oct, F100): the current
 * step open, the steps before it folded into one line, the steps after it one line each; one
 * of those opens at a time, and closes when the current step moves on (TR-B1-04).
 * The Workflow's name opens this run beside the Thread, with every step's state and what it
 * reads (F103). The host runs one step at a time, all of them ("Run all"), or up to a step
 * ("Run to here"); the server runs the steps up to it (`run_to`), and this shows how far it
 * runs, with Stop. At any step the host may switch to another Workflow fed by the outputs so
 * far, which show folded at the foot; the Workflows left fold into a line each (F126).
 */
export default function WorkflowSteps({ focus, progress, runTo, runner, listing, lastEntryNumber }: WorkflowStepsProps) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost, mayWrite, openTurn, stepName, workflowName, workflowNameOf } = useThreadContext();
  const [switching, setSwitching] = useState(false);
  const switchOptions = useSwitchOptions(threadId, `${overview.workflow ?? ""} ${JSON.stringify(progress)}`);
  const order = Object.keys(progress);
  const { steps, plans } = focus;
  // The typed values of the current step: Run, "Run to here" and "Run all" each send them (PC-3).
  const draft = useRunDraft(threadId, focus.current, overview.lastEntryNumber);
  const current = draft.current;
  const [openRow, setOpenRow] = useState<string | null>(null);
  const [rowsOpenedAt, setRowsOpenedAt] = useState(current?.stepKey ?? null);
  if ((current?.stepKey ?? null) !== rowsOpenedAt) {
    setRowsOpenedAt(current?.stepKey ?? null);
    setOpenRow(null);
  }
  const numberOf = (stepKey: string) => steps.get(stepKey)?.number ?? String(order.indexOf(stepKey) + 1);
  const skips = overview.workflowRunSkips;
  const reach = useMemo(
    () =>
      draft.pending
        ? NO_REACH
        : runReach({
            progress,
            current,
            kindOf: (stepKey) => {
              const kind = steps.get(stepKey)?.step?.kind;
              return kind === undefined ? null : stepKindOfDefinition(kind);
            },
            startOf: (stepKey) => steps.get(stepKey)?.start ?? null,
            plans: current === null || draft.plan === null ? plans : new Map([...plans, [current.stepKey, draft.plan]]),
            skips,
          }),
    [progress, current, steps, plans, skips, draft.pending, draft.plan],
  );
  if (overview.workflow === null) return null;
  const workflow = overview.workflow;
  const mayRun = viewerIsHost && mayRunStep(mayWrite, overview.state, null);
  const submitting = runner.state.status === "submitting";
  const runAll = mayRun && runTo === null ? reach.runAll : null;
  const position = current === null ? order.length : current.position - 1;
  const before = order.slice(0, position);
  const after = current === null ? [] : order.slice(current.position);
  // Whether the viewer may run this step now, by its kind: a person step also in a saved Thread.
  const mayRunThis = (stepKey: string) => viewerIsHost && mayRunStep(mayWrite, overview.state, steps.get(stepKey)?.step?.kind ?? null);
  // A step a run skipped runs again like a done one (PC-4).
  const earlier = order.filter((stepKey) => (progress[stepKey] === "done" || progress[stepKey] === "skipped") && mayRunThis(stepKey));
  /** What a step a row waits for is doing in this run, when its plan alone would mislead (TR-B1-02). */
  const progressOf = (stepKey: string): ProducerProgress | null => {
    if (stepKey === current?.stepKey && (current.state === "running" || current.state === "waitingForApproval")) return current.state;
    return progress[stepKey] === "failed" ? "failed" : null;
  };
  const runToStep = (target: string) => {
    runner.act("run_to", target, draft.values);
  };
  /** What a run to `target` skips on the way, named in its button's title. */
  const skipsTitle = (target: string) => {
    const skipped = (skips[target] ?? []).filter((stepKey) => !(progress[stepKey] === "done" || progress[stepKey] === "skipped") && order.indexOf(stepKey) >= (current?.position ?? 1) - 1);
    return skipped.length === 0 ? undefined : t("threads.steps.skips", { steps: skipped.map((stepKey) => `${numberOf(stepKey)}. ${stepName(stepKey)}`).join(", ") });
  };
  const row = (stepKey: string, onRunTo: (() => void) | null) => (
    <StepRow
      key={stepKey}
      stepKey={stepKey}
      number={numberOf(stepKey)}
      step={steps.get(stepKey)}
      state={progress[stepKey]}
      plan={plans.get(stepKey)}
      plans={plans}
      bindings={focus.bindings}
      stepName={stepName}
      onRunTo={onRunTo}
      runToTitle={skipsTitle(stepKey)}
      onRun={progress[stepKey] === "skipped" && mayRunThis(stepKey) ? (values) => { runner.run(stepKey, values); } : null}
      runBusy={submitting || openTurn !== null}
      busy={submitting}
      open={openRow === stepKey}
      onToggle={(open) => { setOpenRow(open ? stepKey : openRow === stepKey ? null : openRow); }}
      progressOf={progressOf}
    />
  );

  return (
    <section aria-label={t("threads.steps.label")} className="app-card space-y-2 p-3">
      <header className="flex flex-wrap items-center gap-2 text-xs">
        <WorkspaceLink route={appPaths.workflowRun(workflow, threadId)} placement="beside" className="app-link font-semibold" title={t("threads.steps.openRun")}>
          {workflowName ?? workflow}
        </WorkspaceLink>
        {overview.workflowActive && !overview.workflowCompleted ? null : (
          <Chip>{overview.workflowCompleted ? t("threads.workflow.completed") : t("threads.workflow.left")}</Chip>
        )}
        <span className="ml-auto flex flex-wrap items-center gap-2">
          {runTo === null ? null : (
            <>
              <Chip tone="info" size="compact">{t("threads.steps.runningTo", { step: `${numberOf(runTo)}. ${stepName(runTo)}` })}</Chip>
              {viewerIsHost ? (
                <AppButton variant="ghost" size="xs" disabled={submitting} onClick={() => { runner.act("run_to", null); }}>
                  {t("threads.steps.stop")}
                </AppButton>
              ) : null}
            </>
          )}
          {runAll === null ? null : (
            <AppButton variant="secondary" size="xs" disabled={submitting} title={skipsTitle(runAll)} onClick={() => { runToStep(runAll); }}>
              {t("threads.steps.runAll")}
            </AppButton>
          )}
          {/* With no step current, as when the Workflow is done, earlier steps can still run again. */}
          {current !== null || earlier.length === 0 ? null : (
            <RunAgainMenu earlier={earlier} stepName={stepName} busy={submitting || openTurn !== null} onRunAgainFrom={(stepKey) => { runner.run(stepKey); }} />
          )}
          {/* A switch is the host's entry in the log, as in a saved Thread too; it runs nothing. */}
          {viewerIsHost && mayWrite && !switching ? (
            <AppButton variant="ghost" size="xs" onClick={() => { setSwitching(true); }}>{t("threads.switch.open")}</AppButton>
          ) : null}
        </span>
      </header>
      {leftWorkflows(switchOptions.options?.made ?? [], workflow).map(({ left, lastStep }) => (
        <p key={left} className="app-text-muted text-xs">
          {lastStep === null
            ? t("threads.switch.earlierUnsettled", { workflow: workflowNameOf(left) ?? t("threads.switch.someWorkflow") })
            : t("threads.switch.earlier", { workflow: workflowNameOf(left) ?? t("threads.switch.someWorkflow"), step: lastStep })}
        </p>
      ))}
      {switching ? (
        switchOptions.options === null ? (
          switchOptions.error === null ? <p className="app-text-muted text-xs">{t("threads.prepare.run.loadingWorkflows")}</p> : <ErrorNotice error={switchOptions.error} compact={true} />
        ) : (
          <WorkflowSwitch options={switchOptions.options} listing={listing} lastEntryNumber={lastEntryNumber} onClose={() => { setSwitching(false); }} />
        )
      ) : null}
      {before.length === 0 ? null : current === null ? (
        <ol className="space-y-0.5">{before.map((stepKey) => row(stepKey, null))}</ol>
      ) : (
        <details>
          <summary className="app-text-muted cursor-pointer text-xs">{t("threads.steps.before", { count: before.length })}</summary>
          <ol className="mt-1 space-y-0.5">{before.map((stepKey) => row(stepKey, null))}</ol>
        </details>
      )}
      <CurrentStep focus={focus} progress={progress} runner={runner} draft={draft} />
      {after.length === 0 ? null : (
        <ol className="space-y-0.5">
          {after.map((stepKey) => row(stepKey, mayRun && runTo !== stepKey && reach.runTo.has(stepKey) ? () => { runToStep(stepKey); } : null))}
        </ol>
      )}
      {current === null && runner.state.status === "failed" ? <ErrorNotice error={runner.state.error} compact={true} /> : null}
      <OutputsSoFar made={switchOptions.options?.made ?? []} />
    </section>
  );
}

/** Each Workflow the Thread left, in the order its steps made something, with the name of its last step that did. */
function leftWorkflows(made: readonly MadeOutput[], current: string): { readonly left: string; readonly lastStep: string | null }[] {
  const left = new Map<string, string | null>();
  for (const output of made) {
    if (output.workflow !== current) left.set(output.workflow, output.stepName);
  }
  return [...left].map(([workflow, lastStep]) => ({ left: workflow, lastStep }));
}
