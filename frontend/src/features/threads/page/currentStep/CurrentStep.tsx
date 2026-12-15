import { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import type { StepDisplayState } from "../../../../api/threads/liveMessages";
import type { WorkflowEdit } from "../../../../api/content/versionDecoders";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { THREAD_STEP_PARAMETER } from "../../../../shared/routing/appPaths";
import { usePaneQuery } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import Chip from "../../../../ui/feedback/Chip";
import { classNames } from "../../../../ui/styles/classNames";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import WorkflowEditButtons from "../../../versions/workflowEdit/WorkflowEditButtons";
import { OptionalChip } from "../../../workflows/graph/NodeControls";
import StepKindMark from "../../../workflows/graph/StepKindMark";
import { stepKindOfDefinition } from "../../../workflows/graph/stepKind";
import { editIntent, useHerePath, useNewThread, useThreadPreparation, type ItemAtVersion } from "../../prepare";
import BlockedState from "../../../../ui/feedback/BlockedState";
import { requirementOf } from "../../../../ui/feedback/requirement";
import PlannedInputsList from "../../stepPlans/PlannedInputsList";
import { plannedInputLabel, namesText, reasonText } from "../../stepPlans/planText";
import { usePromptParts } from "../../stepPlans/usePromptParts";
import { useThreadContext } from "../threadPageContext";
import { useRunRefusalText } from "../useRunRefusal";
import type { StepRunner } from "../useStepRunner";
import ChangeStepMenu from "./ChangeStepMenu";
import RunsWithCard, { type RetryBlock } from "../../llmChoice/RunsWithCard";
import EntryLink from "../../entries/EntryLink";
import RunMarkdown from "../../entries/RunMarkdown";
import { requestTranslation, responseDefinition } from "../../entries/humanStepResponse";
import EntryQuestion from "./EntryQuestion";
import RetryBlockLine from "./RetryBlockLine";
import { stepInputs } from "./stepInputs";
import type { RunDraft } from "./useRunDraft";
import type { StepFocusView } from "./useStepFocus";
import type { FailedAttempt } from "../../entries/turnEnding";
import WaitingStepView from "./WaitingStepView";
import { actionDecision, actionOffer } from "../viewerActions";
import { holdStepTop } from "./holdStepTop";
import StepReads from "../steps/StepReads";
import { STEP_STATE_TONE } from "../../status/stepStateTone";
import { stepStateText } from "../../status/stepStateWords";

interface CurrentStepProps {
  focus: StepFocusView;
  runner: StepRunner;
  /** The values typed into this step, held by the step list (PC-3). */
  draft: RunDraft;
  /** The earlier steps that ran (or a run skipped, PC-4) and this viewer may run again, each by its own decision: the step list's. */
  earlier: readonly string[];
}

/**
 * The step the Thread is at, the one open step of the Workflow's steps (F33, R-11, F100), as
 * slim as its use (F56): the step, what it reads from the project (F103), one question where
 * an input is missing, Run, and "Change step".
 * Module B's plan decides what is asked; what it fills folds under "Filled automatically".
 * Waiting for you holds the person step's answer; Running shows its chip, and Cancel is by
 * the message box; Waiting for approval says what the host's PC must approve, and the step
 * runs once it is approved (TR-B1-01); Failed offers Try again. Nothing failed is retried on
 * its own: a call that may have reached the provider is never repeated automatically (T-11).
 */
export default function CurrentStep({ focus, runner, draft, earlier }: CurrentStepProps) {
  const { t, i18n } = useTranslation();
  const { threadId, overview, viewerIsHost, openTurn, stepName, currentStep: section, highlightedEntry, logFollow } = useThreadContext();
  const refusalWords = useRunRefusalText();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  // Every edit opens a Thread (F51, ADR-0031 D2), so it follows the project's decision on one: a card's Edit only where
  // one may start; the host's Edit, Swap and New step, else unavailable with why (P-B, GS-8).
  const writing = useNewThread(overview.projectId);
  const [editing, setEditing] = useState(false);
  // What stops a failed step's retry from running with a usable LLM: its new LLM being saved, or one its PC doesn't run
  // (#234). Try again waits, saying why, until a usable LLM is saved.
  const [routeBlock, setRouteBlock] = useState<RetryBlock>(null);
  const routeBlockId = useId();
  const { current: focused } = focus;
  const [query] = usePaneQuery();
  const addressedStep = query.get(THREAD_STEP_PARAMETER);
  // An address naming this step (a review's owning step, ADR-0031 D4) brings it into view, held there while it loads (F7).
  const addressedHere = addressedStep !== null && addressedStep === focused?.stepKey;
  // The address's hold and a waiting request's are each their own, so neither ends the other.
  const addressHeld = useRef<() => void>(() => undefined);
  const held = useRef<() => void>(() => undefined);
  useEffect(() => () => { addressHeld.current(); held.current(); }, []);
  useEffect(() => {
    if (!addressedHere || section.current === null) return;
    addressHeld.current();
    addressHeld.current = holdStepTop(section.current);
  }, [addressedHere, section]);
  // A step that waits for you opens at its top, once for each request, not at the log's end above it (usability round
  // 1, 4 Nov: the first screen showed the log's tail and one line of what the step asks to check). An address that names
  // an entry or a step leads instead (Sol review 2, R4), as does the log once the viewer asked something since the step
  // asked, so the answer is found also when the Run opens again (Bärbel's session, 26 Nov).
  const addressed = highlightedEntry !== null || addressedStep !== null || logFollow === "newestEntry";
  const waitingRequest = focused?.state === "waitingForYou" && !addressed ? (focus.waitingRequest?.number ?? null) : null;
  // One the viewer may answer waits for them: it keeps its top in view while its content, such as a review, loads (F7).
  const holds = waitingRequest !== null && actionDecision(overview.viewer, "answer_request", String(waitingRequest)).allowed;
  const shownRequest = useRef<number | null>(null);
  useEffect(() => {
    if (waitingRequest === null) held.current();
    if (waitingRequest === null || shownRequest.current === waitingRequest) return;
    shownRequest.current = waitingRequest;
    // After the log has followed its end on this render, so the step wins.
    requestAnimationFrame(() => {
      const step = section.current;
      if (step === null) return;
      held.current();
      if (holds) held.current = holdStepTop(step);
      else step.scrollIntoView({ block: "start" });
    });
  }, [waitingRequest, holds, section]);
  // A send-back moves the Run on to the step it waits on, which comes into view once for each send-back (14 Dec: "why is
  // nothign being done after i did the send back?").
  const sentBackEntry = addressed ? null : (focus.sentBack?.entry ?? null);
  const shownSendBack = useRef<number | null>(null);
  useEffect(() => {
    if (sentBackEntry === null || shownSendBack.current === sentBackEntry) return;
    shownSendBack.current = sentBackEntry;
    requestAnimationFrame(() => { section.current?.scrollIntoView({ block: "start" }); });
  }, [sentBackEntry, section]);
  const { current, values: runValues, plan: draftPlan, pending: draftPending } = draft;
  // What an agent step's prompt fills itself, before it runs (F148): as its run would fill it with the typed values.
  const agentStep = current !== null && focus.plans.get(current.stepKey)?.stepKind === "agent" && current.state !== "running";
  const parts = usePromptParts(threadId, agentStep ? current.stepKey : null, runValues, overview.lastEntryNumber);
  if (current === null) {
    return null;
  }
  const step = focus.steps.get(current.stepKey);
  const summary = step?.step ?? null;
  const basePlan = focus.plans.get(current.stepKey);
  const plan = draftPlan ?? basePlan;
  const inputs = basePlan === undefined || plan === undefined ? null : stepInputs(basePlan, plan);
  const busy = runner.state.status === "submitting" || openTurn !== null;
  // Module C's decision for this viewer and step (W-22 slices 2 and 4); readiness is the plan's. Refused for who the
  // viewer is, Run says why; refused by where the Run is (closed, a turn open, another request waiting), it isn't offered.
  const running = actionOffer(overview.viewer, "run_step", current.stepKey);
  const mayRun = running !== null && running.refusal === null;
  // A saved Run's step is run by whoever takes the Run over, so Run names that way. The shared saved-Run reason can't:
  // it also refuses Cancel, whose open turn keeps the Run from changing hands (taste round 3, R3-1). A Run that needs
  // no DMW Connector (module C's `needs`) isn't "connected": the Run view's words name its owner, and the take-over
  // where the viewer is offered it.
  const pcTakeOver = running?.refusal === "saved_not_host" && overview.needs.connector;
  const runUnavailable = running?.refusal == null ? undefined : pcTakeOver ? t("threads.current.runSavedNotHost") : refusalWords(running.refusal);
  // Skip refused for who the viewer is stays under Change step and says why; edit and swap stay the host's.
  const skipping = actionOffer(overview.viewer, "skip_step", current.stepKey);
  // Ready says itself by Run, and Needs input by its question; the other states name C's word, as the graph does.
  const labelled = current.state === "ready" || current.state === "needsInput" ? null : current.shown;

  const run = (stepKey: string) => {
    runner.run(stepKey, stepKey === current.stepKey ? runValues : undefined);
  };
  const editItem = (item: ItemAtVersion) => {
    preparation.prepare(editIntent(overview.projectId, item, here));
  };
  const editPinningWorkflow = () => {
    if (step !== undefined) editItem({ itemKind: "workflow", name: step.inWorkflowName ?? step.inWorkflow, reference: step.inWorkflow });
  };
  /**
   * F33's one question (ADR-0033 D4, P5's buttons): update the Workflow that pins the step,
   * in its edit Thread, or derive a new Workflow from it. Deriving edits it as this Run's
   * Workflow runs it, so its save makes the project's own copy and of each Workflow on the way
   * (ADR-0037 D7). Either way the run goes on as a branch once the new version is there (the
   * fork view's "newest versions").
   */
  const editWorkflow = (edit: WorkflowEdit) => {
    setEditing(false);
    if (step === undefined) return;
    if (edit === "update" || overview.workflow === null) {
      editPinningWorkflow();
    } else {
      const pinning = { itemKind: "workflow" as const, name: step.inWorkflowName ?? step.inWorkflow, reference: step.inWorkflow };
      preparation.prepare(editIntent(overview.projectId, pinning, here, { within: overview.workflow }));
    }
  };
  const editsItems = writing.status === "may" ? editItem : null;
  const changing = requirementOf(t, writing.decision);
  const hostChanges = viewerIsHost && changing.shown ? { unavailable: changing.reason ?? undefined } : null;
  // Run and Change step show only where the step can be run now.
  const actionRowShown = running !== null && (current.state === "ready" || current.state === "needsInput" || current.state === "failed");
  // A person step's run takes values as an agent step's does: what no earlier step filled is asked here (A3-1).
  const valuesHere = mayRun ? runValues : null;
  const changeValues = draft.change;
  const labelOf = (name: string) => plannedInputLabel(plan, name);

  const kind = summary === null ? null : stepKindOfDefinition(summary.kind);
  // A person step's request says what it asks, in place of the step's general description: its log entry leaves it here
  // (run-frame P1; IM-THREAD, each fact said once).
  const request = current.state === "waitingForYou" && focus.waitingRequest?.payload.kind === "human_step_requested" ? focus.waitingRequest.payload : null;
  const asks = request === null ? null : (requestTranslation(request, i18n.resolvedLanguage)?.instructions ?? request.instructions);
  const instructions = asks !== null && asks !== "" ? <RunMarkdown content={asks} className="app-markdown text-sm" />
    : summary === null || summary.description === "" ? null : <p className="text-sm">{summary.description}</p>;
  const reviewStep = request !== null && responseDefinition(request.response).kind === "review_change_set";
  const filledParts = parts?.parts.filter((part) => part.source === "selector" && part.input === null && part.text !== null).length ?? 0;
  // Stopped before this agent step (O4), or waiting for what it needs, its prompt comes first, with what is asked; the
  // context it was given stays folded, on demand (#231; review P2-03).
  // A step that needed input keeps its prompt in place while the answer makes it ready (R2-06).
  const stopped = (current.state === "ready" && overview.settings.stop_before_agent_steps === true) || current.state === "needsInput" || focused?.state === "needsInput";
  const promptFirst = agentStep && stopped && plan?.prompt != null;
  // Try again sends what Run would, so it waits for the same plan: none while it is read, none it refuses (review P2-01).
  const retryRefused = draftPending || (plan?.reasons.length ?? 0) > 0;

  return (
    <section
      ref={section}
      aria-label={t("threads.current.label")}
      className={classNames("space-y-3 py-1 pl-3", kind === null ? "" : `app-step-strip app-step-kind-${kind}`, step?.start === "on_request" ? "app-step-optional" : "")}
    >
      <>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="app-title text-sm font-semibold">{step?.number ?? current.position}. {stepName(current.stepKey)}</h3>
            {summary === null ? null : <StepKindMark kind={summary.kind} needsPerson={basePlan?.needsPerson === true} />}
            {step?.start === "on_request" ? <OptionalChip text={t("workflows.node.onRequest")} /> : null}
            {labelled === null ? null : <Chip tone={STEP_STATE_TONE[labelled]} size="compact">{stepStateText(labelled, t)}</Chip>}
          </div>
          {reviewStep ? null : instructions}
          {/* Nothing runs after a send-back until someone runs this step (ADR-0026: a click is required): it says so, with
              the comment its run takes (14 Dec). */}
          {focus.sentBack === null ? null : (
            <div className="space-y-1 text-sm">
              <p className="font-semibold">{t("threads.current.sentBack")}</p>
              {focus.sentBack.comment === null || focus.sentBack.comment === "" ? null : (
                <>
                  <p>{t("threads.current.sentBackComment")}</p>
                  <blockquote className="app-text-muted whitespace-pre-wrap border-l-2 pl-2">{focus.sentBack.comment}</blockquote>
                </>
              )}
            </div>
          )}
          {step === undefined ? null : <StepReads reads={step.reads} node={step} bindings={focus.bindings} />}
          {current.state === "waitingForYou" && focus.waitingRequest?.payload.kind === "human_step_requested" ? (
            <WaitingStepView entry={focus.waitingRequest} payload={focus.waitingRequest.payload} />
          ) : null}
          {/* A review's step header leads into its summary and decision bar; its standing instructions fold below (F7). */}
          {reviewStep && instructions !== null ? (
            <details>
              <summary className="app-text-muted cursor-pointer text-xs">{t("reviews.page.instructions")}</summary>
              {instructions}
            </details>
          ) : null}
          {/* The cause, and whether a call may have reached the provider, are the log's to say; here a line leads there (V234-3).
              An attempt that recorded no problem, stopped or without the step's result, says so instead (F133). */}
          {current.state !== "failed" ? null : endingText(focus.failedEnding, current.shown, t) !== null ? (
            <p className="text-sm">{endingText(focus.failedEnding, current.shown, t)}</p>
          ) : focus.failedAttempt === null ? (
            <p className="text-sm">{t("threads.current.failed")}</p>
          ) : (
            <p className="text-sm">{t("threads.current.attemptFailed")} <EntryLink entry={focus.failedAttempt}>{t("threads.current.seeWhy")}</EntryLink></p>
          )}
          {current.state === "running" || current.state === "waitingForApproval" || current.state === "waitingForYou" || plan === undefined || inputs === null ? null : (
            // Module B plans the step's inputs and takes this run's values for its slots and tool
            // parameters (ADR-0032 D7, built provisionally, awaiting acceptance); a person step's come from earlier steps.
            <>
              <RunsWithCard plan={plan} failed={current.state === "failed"} onRetryBlock={setRouteBlock} />
              {inputs.entry === null ? null : (
                <ul className="grid gap-2">
                  <EntryQuestion input={inputs.entry} />
                </ul>
              )}
              <PlannedInputsList prompt={promptFirst ? plan.prompt : null} contextParts={false} inputs={inputs.asked} parts={parts} stepName={stepName} values={valuesHere} pickItemsIn={overview.projectId} pickAnnotationSetsFor={overview} onChange={changeValues} onEditItem={editsItems} />
              {inputs.otherReasons.length === 0 ? null : <p className={FORM_HELP_TEXT_CLASS}>{inputs.otherReasons.map((reason) => reasonText(reason, t, labelOf)).join(". ")}.</p>}
              {plan.waitsFor.length === 0 ? null : <p className={FORM_HELP_TEXT_CLASS}>{t("threads.plan.waitsFor", { steps: namesText(plan.waitsFor.map((key) => stepName(key)), t) })}</p>}
              {/* Only a passed-over review's hand-on fills it: it waits to be run, like a step on request (#100 cut 1b). */}
              {plan.stepKind !== "human" && plan.inputs.some((input) => input.required && input.source === "handed_on") ? <p className={FORM_HELP_TEXT_CLASS}>{t("threads.current.handedOn")}</p> : null}
              {inputs.folded.length === 0 && plan.prompt === null && parts === null ? null : (
                <details>
                  <summary className="app-text-muted cursor-pointer text-xs">{t("threads.current.filled", { count: inputs.filledCount - (promptFirst ? 1 : 0) + filledParts })}</summary>
                  <div className="mt-2">
                    <PlannedInputsList prompt={promptFirst ? null : plan.prompt} contextParts={true} parts={parts} inputs={inputs.folded} stepName={stepName} values={valuesHere} pickItemsIn={overview.projectId} pickAnnotationSetsFor={overview} onChange={changeValues} onEditItem={editsItems} />
                  </div>
                </details>
              )}
            </>
          )}
          {/* The step's plan or its person request that couldn't be read says so, with a retry, never a silent wait (A3-11). */}
          {focus.readFailed === null ? null : <ErrorNotice error={focus.readFailed} compact={true} title={t("threads.current.stepReadFailed")} onRetry={focus.retryRead} />}
          {/* A plan that couldn't be read for the changed values holds Run and says so, with a retry (R2-01). */}
          {draft.readFailed === null ? null : <ErrorNotice error={draft.readFailed} compact={true} title={t("threads.current.planReadFailed")} onRetry={draft.retryRead} />}
          {actionRowShown ? (
            <div className="flex flex-wrap items-center gap-2">
              {current.state === "failed" ? (
                // What its LLM or PC still lacks is said beside it, at rest (V234-1); a refusal of the person keeps the button's own hint.
                <AppButton variant="primary" size="sm" disabled={busy || !mayRun || routeBlock !== null || retryRefused} unavailable={runUnavailable} aria-describedby={routeBlock === null || runUnavailable !== undefined ? undefined : routeBlockId} onClick={() => { run(current.stepKey); }}>{t("threads.current.tryAgain")}</AppButton>
              ) : (
                <AppButton variant="primary" size="sm" disabled={busy || !mayRun || current.state === "needsInput" || draftPending} unavailable={runUnavailable} onClick={() => { run(current.stepKey); }}>
                  {t("threads.current.run")}
                </AppButton>
              )}
              {skipping !== null || viewerIsHost ? (
              <ChangeStepMenu
                failed={current.state === "failed"}
                busy={busy}
                skip={skipping === null ? null : { unavailable: skipping.refusal === null ? undefined : refusalWords(skipping.refusal) }}
                hostChanges={hostChanges}
                earlier={earlier}
                stepName={stepName}
                onSkip={() => { runner.act("skipped", current.stepKey); }}
                onEdit={() => { setEditing(true); }}
                onSwap={editPinningWorkflow}
                onNewStep={() => { preparation.prepare({ kind: "author", projectId: overview.projectId, returnTo: here, itemKind: "step", draft: null, name: "" }); }}
                onRunAgainFrom={run}
              />
              ) : null}
            </div>
          ) : null}
          {actionRowShown && current.state === "failed" && routeBlock !== null && runUnavailable === undefined ? <RetryBlockLine id={routeBlockId} block={routeBlock} /> : null}
          {/* Edit, Swap and New step say what they need in the menu; who can give it, and Ask, once here (GS-8). */}
          {!actionRowShown || hostChanges === null || !changing.shown || changing.blocked === null ? null : <BlockedState decision={changing.blocked} />}
          {editing && step !== undefined ? (
            <div className="space-y-1">
              <p className={FORM_HELP_TEXT_CLASS}>{t("threads.current.editQuestion")}</p>
              <WorkflowEditButtons projectId={overview.projectId} workflow={step.inWorkflow} workflowName={step.inWorkflowName ?? step.inWorkflow} onChoose={editWorkflow} />
              <AppButton variant="ghost" size="xs" onClick={() => { setEditing(false); }}>{t("threads.current.cancelEdit")}</AppButton>
            </div>
          ) : null}
      </>
      {runner.state.status === "failed" ? <ErrorNotice error={runner.state.error} compact={true} /> : null}
    </section>
  );
}

/**
 * What a failed step says when its latest attempt recorded no problem (F133): it was stopped, or finished without the
 * step's result, perhaps at a limit its turn in the log names (said once there, IM-THREAD). `null` for a recorded
 * problem, which the log says (V234-3). Try again sits beside it.
 */
/** How the attempt ended: module C's cancelled state says so before the log that records it is read. */
function endingText(ending: FailedAttempt | null, shown: StepDisplayState, t: TFunction): string | null {
  if (shown === "cancelled" || ending?.kind === "stopped") return t("threads.current.stopped");
  if (ending?.kind === "noOutput") return t(ending.incomplete === null ? "threads.current.noOutput" : "threads.current.noOutputStopped");
  return null;
}
