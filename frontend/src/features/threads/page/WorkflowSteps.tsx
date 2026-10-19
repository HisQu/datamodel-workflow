import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { newClientKey, requestTurn, workflowAction } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import { STEP_PROGRESS_CHIP } from "../status/stepProgressChip";
import { useThreadContext } from "./threadPageContext";
import WorkflowGraphPanel from "./WorkflowGraphPanel";

interface WorkflowStepsProps {
  progress: Readonly<Record<string, StepProgressState>>;
  lastEntryNumber: number;
  /** The entries held, to link each step of the graph to its latest entry. */
  entries: readonly ThreadEntry[];
}

/**
 * The Workflow's steps and how far each is (T-7 step machine), and leaving the path at any
 * point (FR-WF-4): run or rerun a step now, skip it, or leave and resume the Workflow. The
 * graph shows the same progress on the Workflow's pipeline and inputs (P-14).
 */
export default function WorkflowSteps({ progress, lastEntryNumber, entries }: WorkflowStepsProps) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost, mayWrite, openTurn } = useThreadContext();
  const { state, submit } = useSubmission();
  const [requestKeys] = useState(() => new Map<string, string>());
  const [showGraph, setShowGraph] = useState(false);
  const graphId = useId();
  if (overview.workflow === null) {
    return null;
  }
  const busy = state.status === "submitting" || openTurn !== null;
  // One idempotency key per step and attempt; a new one once that run was requested.
  const keyFor = (stepKey: string) => requestKeys.get(stepKey) ?? requestKeys.set(stepKey, newClientKey()).get(stepKey) ?? newClientKey();

  const run = (stepKey: string) => {
    submit(async () => {
      await requestTurn(threadId, { kind: "step", stepKey, clientRequestId: keyFor(stepKey) });
      requestKeys.delete(stepKey);
    });
  };
  const act = (event: "skipped" | "left" | "resumed", stepKey: string | null) => {
    submit(async () => {
      await workflowAction(threadId, event, stepKey, lastEntryNumber);
    });
  };

  return (
    <section className="app-surface-muted space-y-2 rounded p-3" aria-label={t("threads.workflow.label")}>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="app-title font-semibold">{t("threads.workflow.title")}</span>
        <Link to={appPaths.workflow(overview.workflow)} className="app-link break-all font-mono">{overview.workflow}</Link>
        <span className="app-chip px-2 py-0.5">
          {overview.workflowCompleted ? t("threads.workflow.completed") : overview.workflowActive ? t("threads.workflow.active") : t("threads.workflow.left")}
        </span>
        {viewerIsHost && !overview.workflowCompleted ? (
          <AppButton variant="ghost" size="xs" disabled={busy} onClick={() => { act(overview.workflowActive ? "left" : "resumed", null); }}>
            {overview.workflowActive ? t("threads.workflow.leave") : t("threads.workflow.resume")}
          </AppButton>
        ) : null}
        <AppButton variant="ghost" size="xs" aria-expanded={showGraph} aria-controls={graphId} onClick={() => { setShowGraph(!showGraph); }}>
          {showGraph ? t("threads.workflow.hideGraph") : t("threads.workflow.showGraph")}
        </AppButton>
      </div>
      {showGraph ? (
        <div id={graphId}>
          <WorkflowGraphPanel threadId={threadId} workflow={overview.workflow} progress={progress} entries={entries} />
        </div>
      ) : null}
      <ol className="flex flex-wrap gap-2">
        {Object.entries(progress).map(([stepKey, stepState], index) => (
          <li key={stepKey} className="app-card flex items-center gap-2 px-2 py-1 text-xs">
            <span className="app-text-muted">{index + 1}.</span>
            <span className="font-mono">{stepKey}</span>
            <span className={classNames("app-chip px-1.5 py-0 text-[10px]", STEP_PROGRESS_CHIP[stepState])}>{t(`threads.workflow.states.${stepState}`)}</span>
            {mayWrite && stepState !== "in_progress" ? (
              <AppButton variant="ghost" size="xs" disabled={busy} onClick={() => { run(stepKey); }}>
                {stepState === "done" || stepState === "failed" ? t("threads.workflow.rerun") : t("threads.workflow.run")}
              </AppButton>
            ) : null}
            {viewerIsHost && (stepState === "due" || stepState === "failed") ? (
              <AppButton variant="ghost" size="xs" disabled={busy} onClick={() => { act("skipped", stepKey); }}>
                {t("threads.workflow.skip")}
              </AppButton>
            ) : null}
          </li>
        ))}
      </ol>
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} /> : null}
    </section>
  );
}
