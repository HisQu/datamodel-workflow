import { useCallback } from "react";
import type { Decision } from "../../../api/access/decisions";
import { processTerm } from "../../../api/content/processTerms";
import { listWorkflowsGiving } from "../../../api/content/workflowsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import { projectDecision, useProjects, type ProjectContextValue } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";

/**
 * The project action that lets someone make and publish releases (F17): the groups that hold
 * Releases (GS-2). Every place that offers Release… or publishing asks for this one action; the
 * server asks module A again when the release step runs.
 */
export const RELEASE_ACTION: PermittedAction = "make_release";

/** The core data type a Workflow exports when it makes a release (ADR-0026 slice 3b, ADR-0032). */
export const RELEASE_TYPE = processTerm("Release");

/** The decision every release entry point shows (SOT-02): releasing in `projectId`, known for the chosen project only. */
export function releaseDecision(projects: ProjectContextValue, projectId: string): Decision {
  return projectDecision(projects, projectId, RELEASE_ACTION);
}

/** Starting a Workflow: refused as releasing is where the Workflow gives a release, whose steps only a person who may release answers; else `null`. */
export function releaseStartDecision(release: Decision, givesRelease: boolean): Decision | null {
  return givesRelease && release.refusal !== null ? release : null;
}

/**
 * Whether the starter could answer the chosen Workflow's steps, asked before it starts
 * (Johannes, 12 Nov 10:38): a Workflow that gives a release needs releasing from its person
 * steps on, so the start says so instead of a Run whose first step its starter can't answer.
 * `null` while unknown, for no Workflow, or where nothing stands in the way.
 */
export function useReleaseStartDecision(projectId: string, contentVersion: string | null, workflow: string | null): Decision | null {
  const projects = useProjects();
  const release = releaseDecision(projects, projectId);
  // A project still loading is refused everything; only its loaded decisions say anything.
  const known = projects.selectedProjectId === projectId && projects.selectedProject?.status === "loaded";
  const refused = known && release.refusal !== null;
  // Only someone who may not release needs to know which Workflows give a release.
  const load = useCallback(
    (signal: AbortSignal): Promise<ReadonlySet<string> | null> =>
      !refused || contentVersion === null ? Promise.resolve(null) : listWorkflowsGiving(projectId, contentVersion, RELEASE_TYPE, signal),
    [projectId, contentVersion, refused],
  );
  const { state } = useLoad(load);
  if (!refused || workflow === null || state.status !== "loaded" || state.value === null) return null;
  return releaseStartDecision(release, state.value.has(workflow));
}
