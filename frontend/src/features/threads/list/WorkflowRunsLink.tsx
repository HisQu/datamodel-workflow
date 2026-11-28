import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { countRunsOfWorkflow } from "../../../api/threads/threadsApi";
import { WorkspaceLink } from "../../../shell/workspace";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import { useProjectThreads } from "../data/useProjectThreads";

/**
 * The way from a Workflow to its Runs (#192): a link, with how many follow it now as module C
 * counts them, that opens the latest of them with the Runs sidebar listing only this
 * Workflow's Runs. Nothing while they are read, or where none follows it.
 */
export default function WorkflowRunsLink({ projectId, workflow, className }: { projectId: string; workflow: string; className?: string }) {
  const { t } = useTranslation();
  const { state } = useProjectThreads(projectId, workflow);
  const count = useCallback((signal: AbortSignal) => countRunsOfWorkflow(projectId, workflow, signal), [projectId, workflow]);
  const { state: counted } = useLoad(count);
  const latest = state.status === "loaded" ? state.value[0] : undefined;
  if (latest === undefined || counted.status !== "loaded") return null;
  return (
    <WorkspaceLink route={appPaths.runOfWorkflow(latest.threadId, workflow)} className={className}>
      {t("workflows.view.runs", { count: counted.value })}
    </WorkspaceLink>
  );
}
