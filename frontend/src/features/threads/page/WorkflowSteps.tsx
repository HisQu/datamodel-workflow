import { useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import type { LoadHandle } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import type { LoadedProcess } from "../../workflows/data/processCatalogue";
import { stepNumbers } from "../../workflows/model/workflowGraph";
import { keptNotesOf } from "../hosting/forkVersions";
import KeptInputNoteLine from "../hosting/KeptInputNoteLine";
import { STEP_PROGRESS_CHIP } from "../status/stepProgressChip";
import { useThreadContext } from "./threadPageContext";
import type { StepRunner } from "./useStepRunner";
import WorkflowGraphPanel from "./WorkflowGraphPanel";

interface WorkflowStepsProps {
  progress: Readonly<Record<string, StepProgressState>>;
  /** The entries held, to link each step of the graph to its latest entry. */
  entries: readonly ThreadEntry[];
  process: LoadHandle<LoadedProcess | null>;
  runner: StepRunner;
}

/**
 * The Workflow's steps and how far each is (T-7 step machine), and leaving the path at any
 * point (FR-WF-4): run or rerun a step now, skip it, or leave and resume the Workflow. The
 * graph shows the same progress on the Workflow's pipeline and inputs (P-14).
 */
export default function WorkflowSteps({ progress, entries, process, runner }: WorkflowStepsProps) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost, mayWrite, openTurn, stepName, workflowName } = useThreadContext();
  const [showGraph, setShowGraph] = useState(false);
  const graphId = useId();
  // The Workflow view's numbers (`1.1` inside a sub-workflow), once the Workflow is read.
  const loaded = process.state.status === "loaded" ? process.state.value : null;
  const numbers = useMemo(() => (loaded === null ? new Map<string, string>() : stepNumbers(loaded.workflow, loaded.catalogue)), [loaded]);
  if (overview.workflow === null) {
    return null;
  }
  const busy = runner.state.status === "submitting" || openTurn !== null;

  return (
    <section className="app-surface-muted space-y-2 rounded p-3" aria-label={t("threads.workflow.label")}>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="app-title font-semibold">{t("threads.workflow.title")}</span>
        <Link to={appPaths.workflow(overview.workflow)} className="app-link" title={overview.workflow}>{workflowName ?? overview.workflow}</Link>
        {overview.workflowActive && !overview.workflowCompleted ? null : (
          <span className="app-chip px-2 py-0.5">{overview.workflowCompleted ? t("threads.workflow.completed") : t("threads.workflow.left")}</span>
        )}
        {viewerIsHost && !overview.workflowCompleted ? (
          <AppButton variant="ghost" size="xs" disabled={busy} onClick={() => { runner.act(overview.workflowActive ? "left" : "resumed", null); }}>
            {overview.workflowActive ? t("threads.workflow.leave") : t("threads.workflow.resume")}
          </AppButton>
        ) : null}
        <AppButton variant="ghost" size="xs" aria-expanded={showGraph} aria-controls={graphId} onClick={() => { setShowGraph(!showGraph); }}>
          {showGraph ? t("threads.workflow.hideGraph") : t("threads.workflow.showGraph")}
        </AppButton>
      </div>
      {showGraph ? (
        <div id={graphId}>
          <WorkflowGraphPanel threadId={threadId} process={process} progress={progress} entries={entries} />
        </div>
      ) : null}
      <ol className="flex flex-wrap gap-2">
        {Object.entries(progress).map(([stepKey, stepState]) => (
          <li key={stepKey} className="app-card flex items-center gap-2 px-2 py-1 text-xs">
            {numbers.has(stepKey) ? <span className="app-text-muted font-mono">{numbers.get(stepKey)}</span> : null}
            <span title={stepKey}>{stepName(stepKey)}</span>
            <span className={classNames("app-chip px-1.5 py-0 text-[10px]", STEP_PROGRESS_CHIP[stepState])}>{t(`threads.workflow.states.${stepState}`)}</span>
            {keptNotesOf(overview.keptInputNotes, stepKey, stepState).map((note) => (
              <KeptInputNoteLine key={`${note.input}:${note.read}`} note={note} className="app-text-muted text-[10px]" />
            ))}
            {mayWrite && stepState !== "in_progress" ? (
              <AppButton variant="ghost" size="xs" disabled={busy} onClick={() => { runner.run(stepKey); }}>
                {stepState === "done" || stepState === "failed" ? t("threads.workflow.rerun") : t("threads.workflow.run")}
              </AppButton>
            ) : null}
            {viewerIsHost && (stepState === "due" || stepState === "failed") ? (
              <AppButton variant="ghost" size="xs" disabled={busy} onClick={() => { runner.act("skipped", stepKey); }}>
                {t("threads.workflow.skip")}
              </AppButton>
            ) : null}
          </li>
        ))}
      </ol>
      {runner.state.status === "failed" ? <ErrorNotice error={runner.state.error} compact={true} /> : null}
    </section>
  );
}
