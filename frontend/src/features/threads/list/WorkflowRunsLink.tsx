import { useTranslation } from "react-i18next";
import { WorkspaceLink } from "../../../shell/workspace";
import { appPaths } from "../../../shared/routing/appPaths";
import { useProjectThreads } from "../data/useProjectThreads";
import { byRecentActivity } from "./projectThreads";
import { runsOfWorkflow } from "./workflowRuns";

/**
 * The way from a Workflow to its Runs (#192): a link, with how many follow it now, that opens
 * the latest of them with the Runs sidebar listing only this Workflow's Runs. Nothing while
 * the project's Runs are read, or where none follows it.
 */
export default function WorkflowRunsLink({ projectId, workflow, className }: { projectId: string; workflow: string; className?: string }) {
  const { t } = useTranslation();
  const { state } = useProjectThreads(projectId);
  const runs = state.status === "loaded" ? runsOfWorkflow(state.value, workflow).toSorted(byRecentActivity) : [];
  const latest = runs[0];
  if (latest === undefined) return null;
  return (
    <WorkspaceLink route={appPaths.runOfWorkflow(latest.threadId, workflow)} className={className}>
      {t("workflows.view.runs", { count: runs.length })}
    </WorkspaceLink>
  );
}
