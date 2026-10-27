import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { WorkflowEdit } from "../../../../api/content/versionDecoders";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { appPaths } from "../../../../shared/routing/appPaths";
import { useWorkspace } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import Chip from "../../../../ui/feedback/Chip";
import type { ChipTone } from "../../../../ui/styles/chipStyles";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import WorkflowEditButtons from "../../../versions/workflowEdit/WorkflowEditButtons";
import { HumanStepAnswer } from "../../entries/HumanStepEntries";
import { editIntent, useHerePath, useThreadPreparation } from "../../prepare";
import { useThreadContext } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import type { CurrentStepState } from "./stepFocus";
import DefaultScopeChoice from "./DefaultScopeChoice";
import { inputsOfStep, missingInputs } from "./stepInputs";
import StepInputsList, { type RunValues } from "./StepInputsList";
import type { StepFocusView } from "./useStepFocus";

const STATE_TONE: Readonly<Record<CurrentStepState, ChipTone>> = {
  needsInput: "warning",
  ready: "info",
  waitingForYou: "warning",
  running: "info",
  failed: "danger",
};

/** Values changed for one step's next attempt (S2: never carried to another step). */
interface RunValuesDraft {
  readonly forStep: string;
  readonly values: RunValues;
}

const NO_DRAFT: RunValuesDraft = { forStep: "", values: {} };

interface CurrentStepProps {
  focus: StepFocusView;
  progress: Readonly<Record<string, StepProgressState>>;
  runner: StepRunner;
}

/**
 * The step the Thread is at, in its own place above the message box (F33, R-11): its name,
 * kind, state and what it needs, with its controls here. Ready runs it; Needs input says what
 * is missing; Waiting for you holds the person step's answer; Running points at Cancel by the
 * message box; Failed offers recovery. Nothing is retried on its own: a call that may have
 * reached the provider is never repeated automatically (T-11).
 */
export default function CurrentStep({ focus, progress, runner }: CurrentStepProps) {
  const { t } = useTranslation();
  const { overview, viewerIsHost, mayWrite, openTurn, stepName, workflowName } = useThreadContext();
  const workspace = useWorkspace();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const [draft, setDraft] = useState<RunValuesDraft>(NO_DRAFT);
  const [editing, setEditing] = useState(false);
  const { current } = focus;
  const runValues = current !== null && draft.forStep === current.stepKey ? draft.values : NO_DRAFT.values;
  // Once the request went through, the step runs: its values were sent with it, so they go.
  if (current?.state === "running" && draft.forStep === current.stepKey) {
    setDraft(NO_DRAFT);
  }
  if (overview.workflow === null) {
    return null;
  }
  const workflow = overview.workflow;
  const step = current === null ? undefined : focus.steps.get(current.stepKey);
  const summary = step?.step ?? null;
  const inputs = step === undefined ? [] : inputsOfStep(step, { threadHasSubject: overview.bindings.subject !== null, progressOf: (key) => progress[key] });
  // An input given a value for this run no longer waits; a step waits until such values cover all it lacks.
  const missing = missingInputs(inputs).filter((input) => runValues[input.name] === undefined);
  const waitsForInput = current?.state === "needsInput" && (missing.length > 0 || Object.keys(runValues).length === 0);
  const busy = runner.state.status === "submitting" || openTurn !== null;
  const mayRun = mayWrite && overview.state === "live";
  const changedValues = Object.keys(runValues).length > 0;

  const run = (stepKey: string) => {
    runner.run(stepKey, stepKey === current?.stepKey ? runValues : undefined);
  };
  const editStep = () => {
    if (summary !== null) preparation.prepare(editIntent(overview.projectId, { itemKind: "step", name: summary.name, reference: summary.reference }, here));
  };
  const swapStep = () => {
    if (step !== undefined) workspace.open(appPaths.workflowEditStep(step.inWorkflow, step.stepKey), { placement: "beside" });
  };
  /**
   * F33's one question (ADR-0033 D4, P5's buttons): update the Workflow that pins the step,
   * in its editor at this step, or derive a new Workflow from it. Either way the run goes on
   * as a branch once the new version is there (the fork view's "newest versions").
   */
  const editWorkflow = (edit: WorkflowEdit) => {
    setEditing(false);
    if (step === undefined) return;
    if (edit === "update") {
      swapStep();
    } else {
      preparation.prepare({
        kind: "author",
        projectId: overview.projectId,
        returnTo: here,
        itemKind: "workflow",
        draft: { derived_from: [step.inWorkflow], edit_step: step.stepKey },
        name: step.inWorkflowName ?? "",
      });
    }
  };
  const earlier = Object.entries(progress).filter(([, state]) => state === "done");

  return (
    <section aria-label={t("threads.current.label")} className="app-card space-y-3 p-3">
      <header className="flex flex-wrap items-center gap-2 text-xs">
        <button type="button" className="app-link" title={workflow} onClick={() => { workspace.open(appPaths.workflow(workflow), { placement: "beside" }); }}>
          {current === null
            ? workflowName ?? workflow
            : t("threads.current.position", { position: current.position, total: focus.total, workflow: workflowName ?? workflow })}
        </button>
        {overview.workflowActive && !overview.workflowCompleted ? null : (
          <Chip>{overview.workflowCompleted ? t("threads.workflow.completed") : t("threads.workflow.left")}</Chip>
        )}
        {viewerIsHost && !overview.workflowCompleted ? (
          <AppButton variant="ghost" size="xs" disabled={busy} onClick={() => { runner.act(overview.workflowActive ? "left" : "resumed", null); }}>
            {overview.workflowActive ? t("threads.workflow.leave") : t("threads.workflow.resume")}
          </AppButton>
        ) : null}
        {earlier.length === 0 || !mayRun ? null : (
          <details className="ml-auto">
            <summary className="app-text-muted cursor-pointer">{t("threads.current.earlier", { count: earlier.length })}</summary>
            <ul className="mt-1 space-y-1">
              {earlier.map(([stepKey]) => (
                <li key={stepKey} className="flex items-center gap-2">
                  <span>{stepName(stepKey)}</span>
                  <AppButton variant="ghost" size="xs" disabled={busy} onClick={() => { run(stepKey); }}>{t("threads.current.runAgainFromHere")}</AppButton>
                </li>
              ))}
            </ul>
          </details>
        )}
      </header>
      {current === null ? null : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="app-title text-sm font-semibold">{current.position}. {stepName(current.stepKey)}</h3>
            {summary === null ? null : <Chip size="compact">{t(`threads.current.kinds.${summary.kind}`)}</Chip>}
            <Chip tone={STATE_TONE[current.state]} size="compact">{t(`threads.current.states.${current.state}`)}</Chip>
          </div>
          {summary === null || summary.description === "" ? null : <p className="text-sm">{summary.description}</p>}
          {current.state === "waitingForYou" && focus.waitingRequest?.payload.kind === "human_step_requested" ? (
            mayWrite ? <HumanStepAnswer entry={focus.waitingRequest} payload={focus.waitingRequest.payload} /> : <p className={FORM_HELP_TEXT_CLASS}>{t("threads.humanStep.cannotAnswer")}</p>
          ) : null}
          {current.state === "running" ? <p className={FORM_HELP_TEXT_CLASS}>{t("threads.current.running")}</p> : null}
          {current.state === "failed" ? <p className="text-sm">{t(summary?.kind === "agent" ? "threads.current.failedAgent" : "threads.current.failed")}</p> : null}
          {current.state === "running" || current.state === "waitingForYou" ? null : (
            // Module B's step run takes values for an agent step's slots and refuses them for tool steps
            // (ADR-0032 D7, `not_taken_by_this_step`); tool parameters by value are its follow-up. Then the
            // tool step's settings become editable here too.
            <StepInputsList inputs={inputs} runValues={summary?.kind === "agent" && mayRun ? runValues : null} onRunValuesChange={(values) => { setDraft({ forStep: current.stepKey, values }); }} />
          )}
          {changedValues ? <DefaultScopeChoice onNewStepVersion={editStep} /> : null}
          {waitsForInput ? (
            <p className={FORM_HELP_TEXT_CLASS}>{t("threads.current.needs", { inputs: missing.map((input) => input.name).join(", ") })}</p>
          ) : null}
          {(current.state === "ready" || current.state === "needsInput" || current.state === "failed") && !mayRun ? (
            <p className={FORM_HELP_TEXT_CLASS}>{t(viewerIsHost ? "threads.current.goLiveToRun" : "threads.current.hostRuns")}</p>
          ) : null}
          {viewerIsHost && (current.state === "ready" || current.state === "needsInput" || current.state === "failed") ? (
            <div className="flex flex-wrap items-center gap-2">
              {current.state === "failed" ? (
                <AppButton variant="primary" size="sm" disabled={busy || !mayRun} onClick={() => { run(current.stepKey); }}>{t("threads.current.tryAgain")}</AppButton>
              ) : (
                <AppButton variant="primary" size="sm" disabled={busy || !mayRun || waitsForInput} onClick={() => { run(current.stepKey); }}>
                  {t("threads.current.run", { step: stepName(current.stepKey) })}
                </AppButton>
              )}
              <AppButton variant="secondary" size="sm" disabled={busy} onClick={() => { runner.act("skipped", current.stepKey); }}>{t("threads.current.skip")}</AppButton>
              <AppButton variant="ghost" size="sm" aria-expanded={editing} onClick={() => { setEditing(!editing); }}>
                {current.state === "failed" ? t("threads.current.editAndTryAgain") : t("threads.current.edit")}
              </AppButton>
              <AppButton variant="ghost" size="sm" onClick={swapStep}>
                {current.state === "failed" ? t("threads.current.recoveryStep") : t("threads.current.swap")}
              </AppButton>
              <AppButton
                variant="ghost"
                size="sm"
                onClick={() => { preparation.prepare({ kind: "author", projectId: overview.projectId, returnTo: here, itemKind: "step", draft: null, name: "" }); }}
              >
                {t("threads.current.newStep")}
              </AppButton>
            </div>
          ) : null}
          {editing && step !== undefined ? (
            <div className="space-y-1">
              <p className={FORM_HELP_TEXT_CLASS}>{t("threads.current.editQuestion")}</p>
              <WorkflowEditButtons projectId={overview.projectId} workflow={step.inWorkflow} workflowName={step.inWorkflowName ?? step.inWorkflow} onChoose={editWorkflow} />
            </div>
          ) : null}
        </>
      )}
      {runner.state.status === "failed" ? <ErrorNotice error={runner.state.error} compact={true} /> : null}
    </section>
  );
}
