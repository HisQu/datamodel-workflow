import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { WorkflowEdit } from "../../../../api/content/versionDecoders";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { appPaths, THREAD_STEP_PARAMETER } from "../../../../shared/routing/appPaths";
import { usePaneQuery, useWorkspace } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import Chip from "../../../../ui/feedback/Chip";
import type { ChipTone } from "../../../../ui/styles/chipStyles";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import WorkflowEditButtons from "../../../versions/workflowEdit/WorkflowEditButtons";
import { editIntent, useHerePath, useThreadPreparation, type ItemAtVersion } from "../../prepare";
import PlannedInputsList, { type GivenValues } from "../../stepPlans/PlannedInputsList";
import { namesText, reasonText } from "../../stepPlans/planText";
import { useThreadContext } from "../threadPageContext";
import type { StepRunner } from "../useStepRunner";
import ChangeStepMenu, { RunAgainMenu } from "./ChangeStepMenu";
import DefaultScopeChoice from "./DefaultScopeChoice";
import EntryQuestion from "./EntryQuestion";
import { withDraft, type LabelledStepState } from "./stepFocus";
import { stepInputs } from "./stepInputs";
import { useDraftStepPlan } from "./useDraftStepPlan";
import type { StepFocusView } from "./useStepFocus";
import WaitingStepView from "./WaitingStepView";
import { CURRENT_STEP_ELEMENT_ID } from "./currentStepElement";

/** The tone of each state the step names in a chip (`LABELLED_STEP_STATES`). */
const STATE_TONE: Readonly<Record<LabelledStepState, ChipTone>> = {
  waitingForYou: "warning",
  running: "info",
  failed: "danger",
};

/** Values changed for one step's next attempt (S2: never carried to another step). */
interface RunValuesDraft {
  readonly forStep: string;
  readonly values: GivenValues;
}

const NO_DRAFT: RunValuesDraft = { forStep: "", values: {} };

interface CurrentStepProps {
  focus: StepFocusView;
  progress: Readonly<Record<string, StepProgressState>>;
  runner: StepRunner;
}

/**
 * The step the Thread is at, in its own place above the message box (F33, R-11), as slim as
 * its use (F56): the step, one question where an input is missing, Run, and "Change step".
 * Module B's plan decides what is asked; what it fills folds under "Filled automatically".
 * Waiting for you holds the person step's answer; Running shows its chip, and Cancel is by
 * the message box; Failed offers Try again. Nothing is retried on its own: a call that may
 * have reached the provider is never repeated automatically (T-11).
 */
export default function CurrentStep({ focus, progress, runner }: CurrentStepProps) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost, mayWrite, openTurn, stepName, workflowName } = useThreadContext();
  const workspace = useWorkspace();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const [draft, setDraft] = useState<RunValuesDraft>(NO_DRAFT);
  const [editing, setEditing] = useState(false);
  const { current: focused } = focus;
  const [query] = usePaneQuery();
  const addressedStep = query.get(THREAD_STEP_PARAMETER);
  const section = useRef<HTMLElement>(null);
  // An address naming this step (a review's owning step, ADR-0031 D4) brings it into view once.
  const addressedHere = addressedStep !== null && addressedStep === focused?.stepKey;
  useEffect(() => {
    if (addressedHere) section.current?.scrollIntoView({ block: "start" });
  }, [addressedHere]);
  const runValues = focused !== null && draft.forStep === focused.stepKey ? draft.values : NO_DRAFT.values;
  // Once the request went through, the step runs: its values were sent with it, so they go.
  if (focused?.state === "running" && draft.forStep === focused.stepKey) {
    setDraft(NO_DRAFT);
  }
  const draftPlan = useDraftStepPlan(threadId, focused?.stepKey ?? null, runValues, overview.lastEntryNumber);
  // Run follows module B's answer for the changed values, and waits while it comes.
  const { current, pending: draftPending } = withDraft(focused, Object.keys(runValues).length > 0, draftPlan === null ? null : draftPlan.reasons.length);
  if (overview.workflow === null) {
    return null;
  }
  const workflow = overview.workflow;
  const step = current === null ? undefined : focus.steps.get(current.stepKey);
  const summary = step?.step ?? null;
  const basePlan = current === null ? undefined : focus.plans.get(current.stepKey);
  const plan = draftPlan ?? basePlan;
  const inputs = basePlan === undefined || plan === undefined ? null : stepInputs(basePlan, plan);
  const busy = runner.state.status === "submitting" || openTurn !== null;
  // A person step needs no connector: whoever may write asks its participants, also in a
  // saved Thread, as the server allows (an "Edit an item" Thread has no connector).
  const mayRun = mayWrite && (overview.state === "live" || summary?.kind === "human");
  const changedValues = Object.keys(runValues).length > 0;
  const labelled = current === null || current.state === "ready" || current.state === "needsInput" ? null : current.state;
  const earlier = Object.entries(progress).flatMap(([stepKey, state]) => (state === "done" ? [stepKey] : []));

  const run = (stepKey: string) => {
    runner.run(stepKey, stepKey === current?.stepKey ? runValues : undefined);
  };
  // Every edit opens a Thread (F51, ADR-0031 D2), never the Workflow editor.
  const editItem = (item: ItemAtVersion) => {
    preparation.prepare(editIntent(overview.projectId, item, here));
  };
  const editStep = () => {
    if (summary !== null) editItem({ itemKind: "step", name: summary.name, reference: summary.reference });
  };
  const editPinningWorkflow = () => {
    if (step !== undefined) editItem({ itemKind: "workflow", name: step.inWorkflowName ?? step.inWorkflow, reference: step.inWorkflow });
  };
  /**
   * F33's one question (ADR-0033 D4, P5's buttons): update the Workflow that pins the step,
   * in its edit Thread, or derive a new Workflow from it. Either way the run goes on as a
   * branch once the new version is there (the fork view's "newest versions").
   */
  const editWorkflow = (edit: WorkflowEdit) => {
    setEditing(false);
    if (step === undefined) return;
    if (edit === "update") {
      editPinningWorkflow();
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
  const valuesHere = mayRun && plan?.stepKind !== "human" ? runValues : null;
  const changeValues = (values: GivenValues) => {
    if (current !== null) setDraft({ forStep: current.stepKey, values });
  };
  const labelOf = (name: string) => plan?.inputs.find((input) => input.name === name)?.label ?? name;

  return (
    <section ref={section} id={CURRENT_STEP_ELEMENT_ID} aria-label={t("threads.current.label")} className="app-card space-y-3 p-3">
      <header className="flex flex-wrap items-center gap-2 text-xs">
        <button type="button" className="app-link" title={workflow} onClick={() => { workspace.open(appPaths.workflow(workflow), { placement: "beside" }); }}>
          {current === null
            ? workflowName ?? workflow
            : t("threads.current.position", { position: current.position, total: focus.total, workflow: workflowName ?? workflow })}
        </button>
        {overview.workflowActive && !overview.workflowCompleted ? null : (
          <Chip>{overview.workflowCompleted ? t("threads.workflow.completed") : t("threads.workflow.left")}</Chip>
        )}
        {/* With no step current, as when the Workflow is done, earlier steps can still run again. */}
        {current !== null || !mayRun || earlier.length === 0 ? null : (
          <span className="ml-auto">
            <RunAgainMenu earlier={earlier} stepName={stepName} busy={busy} onRunAgainFrom={run} />
          </span>
        )}
      </header>
      {current === null ? null : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="app-title text-sm font-semibold">{current.position}. {stepName(current.stepKey)}</h3>
            {summary === null ? null : <Chip size="compact">{t(`threads.current.kinds.${summary.kind}`)}</Chip>}
            {labelled === null ? null : <Chip tone={STATE_TONE[labelled]} size="compact">{t(`threads.current.states.${labelled}`)}</Chip>}
          </div>
          {summary === null || summary.description === "" ? null : <p className="text-sm">{summary.description}</p>}
          {current.state === "waitingForYou" && focus.waitingRequest?.payload.kind === "human_step_requested" ? (
            <WaitingStepView entry={focus.waitingRequest} payload={focus.waitingRequest.payload} />
          ) : null}
          {current.state === "failed" ? <p className="text-sm">{t(summary?.kind === "agent" ? "threads.current.failedAgent" : "threads.current.failed")}</p> : null}
          {current.state === "running" || current.state === "waitingForYou" || plan === undefined || inputs === null ? null : (
            // Module B plans the step's inputs and takes this run's values for its slots and tool
            // parameters (ADR-0032 D7, built provisionally, awaiting acceptance); a person step's come from earlier steps.
            <>
              {inputs.entry === null ? null : (
                <ul className="grid gap-2">
                  <EntryQuestion input={inputs.entry} />
                </ul>
              )}
              <PlannedInputsList inputs={inputs.asked} stepName={stepName} values={valuesHere} pickItemsIn={overview.projectId} onChange={changeValues} onEditItem={editItem} />
              {inputs.otherReasons.length === 0 ? null : <p className={FORM_HELP_TEXT_CLASS}>{inputs.otherReasons.map((reason) => reasonText(reason, t, labelOf)).join(". ")}.</p>}
              {plan.waitsFor.length === 0 ? null : <p className={FORM_HELP_TEXT_CLASS}>{t("threads.plan.waitsFor", { steps: namesText(plan.waitsFor.map((key) => stepName(key)), t) })}</p>}
              {inputs.folded.length === 0 && plan.prompt === null ? null : (
                <details>
                  <summary className="app-text-muted cursor-pointer text-xs">{t("threads.current.filled", { count: inputs.filledCount })}</summary>
                  <div className="mt-2">
                    <PlannedInputsList prompt={plan.prompt} inputs={inputs.folded} stepName={stepName} values={valuesHere} pickItemsIn={overview.projectId} onChange={changeValues} onEditItem={editItem} />
                  </div>
                </details>
              )}
            </>
          )}
          {changedValues ? <DefaultScopeChoice onNewStepVersion={editStep} /> : null}
          {viewerIsHost && (current.state === "ready" || current.state === "needsInput" || current.state === "failed") ? (
            <div className="flex flex-wrap items-center gap-2">
              {current.state === "failed" ? (
                <AppButton variant="primary" size="sm" disabled={busy || !mayRun} onClick={() => { run(current.stepKey); }}>{t("threads.current.tryAgain")}</AppButton>
              ) : (
                <AppButton variant="primary" size="sm" disabled={busy || !mayRun || current.state === "needsInput" || draftPending} onClick={() => { run(current.stepKey); }}>
                  {t("threads.current.run")}
                </AppButton>
              )}
              <ChangeStepMenu
                failed={current.state === "failed"}
                busy={busy}
                earlier={mayRun ? earlier : []}
                stepName={stepName}
                onSkip={() => { runner.act("skipped", current.stepKey); }}
                onEdit={() => { setEditing(true); }}
                onSwap={editPinningWorkflow}
                onNewStep={() => { preparation.prepare({ kind: "author", projectId: overview.projectId, returnTo: here, itemKind: "step", draft: null, name: "" }); }}
                onRunAgainFrom={run}
              />
            </div>
          ) : null}
          {editing && step !== undefined ? (
            <div className="space-y-1">
              <p className={FORM_HELP_TEXT_CLASS}>{t("threads.current.editQuestion")}</p>
              <WorkflowEditButtons projectId={overview.projectId} workflow={step.inWorkflow} workflowName={step.inWorkflowName ?? step.inWorkflow} onChoose={editWorkflow} />
              <AppButton variant="ghost" size="xs" onClick={() => { setEditing(false); }}>{t("threads.current.cancelEdit")}</AppButton>
            </div>
          ) : null}
        </>
      )}
      {runner.state.status === "failed" ? <ErrorNotice error={runner.state.error} compact={true} /> : null}
    </section>
  );
}
