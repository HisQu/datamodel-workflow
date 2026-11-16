import { useCallback } from "react";
import type { Decision } from "../../../api/access/decisions";
import { processTerm } from "../../../api/content/processTerms";
import { listWorkflowsThatGive } from "../../../api/content/workflowsApi";
import { overviewDecision, readProject } from "../../../api/projectsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import type { UiError } from "../../../errors/uiError";
import { projectDecision, useProjects, type ProjectContextValue } from "../../../projects/projectContext";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";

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

/**
 * Whether the starter could answer the chosen Workflow's steps, asked before it starts (Johannes,
 * 12 Nov 10:38): `clear` where nothing stands in the way, `checking` while that is unknown,
 * `refused` where the Workflow gives a release, whose person steps only someone who may release
 * answers, and `failed` where the Workflows that give one couldn't be read. Start waits for `clear`.
 */
export type ReleaseStartCheck =
  | { readonly status: "clear" }
  | { readonly status: "checking" }
  | { readonly status: "refused"; readonly decision: Decision }
  | { readonly status: "failed"; readonly error: UiError; readonly retry: () => void };

const CLEAR: ReleaseStartCheck = { status: "clear" };
const CHECKING: ReleaseStartCheck = { status: "checking" };

/**
 * The check for `workflow`, from the starter's decision on releasing in the start's project and
 * the Workflows that give a release (`null`: not asked, as nothing is refused). `retry` reads
 * whichever failed again.
 */
export function releaseStartCheck(
  workflow: string | null,
  release: LoadState<Decision>,
  giving: LoadState<ReadonlySet<string> | null>,
  retry: () => void,
): ReleaseStartCheck {
  if (workflow === null) return CLEAR;
  if (release.status === "failed") return { status: "failed", error: release.error, retry };
  if (release.status === "loading") return CHECKING;
  if (release.value.refusal === null) return CLEAR;
  if (giving.status === "failed") return { status: "failed", error: giving.error, retry };
  if (giving.status === "loading" || giving.value === null) return CHECKING;
  return giving.value.has(workflow) ? { status: "refused", decision: release.value } : CLEAR;
}

/**
 * The release check of a start in `projectId` at `contentVersion`. The starter's decision is the
 * one for the start's own project: the chosen project's, or read for it where another is chosen
 * or the chosen one's failed to load. Whether a Workflow gives a release is module B's answer from
 * its outputs, whatever it starts from: one that needs a document gives one as much as one that
 * needs nothing.
 */
export function useReleaseStartCheck(projectId: string, contentVersion: string | null, workflow: string | null): ReleaseStartCheck {
  const projects = useProjects();
  const chosen = projects.selectedProjectId === projectId ? projects.selectedProject : null;
  const readsItsOwn = chosen === null || chosen.status === "failed";
  const loadOwn = useCallback(
    (signal: AbortSignal): Promise<Decision | null> =>
      readsItsOwn ? readProject(projectId, signal).then((overview) => overviewDecision(overview, RELEASE_ACTION)) : Promise.resolve(null),
    [projectId, readsItsOwn],
  );
  const own = useLoad(loadOwn);
  const release = starterRelease(chosen, own.state, projects, projectId);
  const refused = release.status === "loaded" && release.value.refusal !== null;
  // Only someone who may not release needs to know which Workflows give a release.
  const loadGiving = useCallback(
    (signal: AbortSignal): Promise<ReadonlySet<string> | null> =>
      !refused || contentVersion === null ? Promise.resolve(null) : listWorkflowsThatGive(projectId, contentVersion, RELEASE_TYPE, signal),
    [projectId, contentVersion, refused],
  );
  const giving = useLoad(loadGiving);
  const { reload: reloadOwn } = own;
  const { reload: reloadGiving } = giving;
  const retry = useCallback(() => {
    reloadOwn();
    reloadGiving();
  }, [reloadOwn, reloadGiving]);
  return releaseStartCheck(workflow, release, giving.state, retry);
}

/** The starter's decision on releasing in `projectId`: the chosen project's while it is that one, else its own read. */
function starterRelease(
  chosen: ProjectContextValue["selectedProject"],
  own: LoadState<Decision | null>,
  projects: ProjectContextValue,
  projectId: string,
): LoadState<Decision> {
  if (chosen?.status === "loaded") return { status: "loaded", value: releaseDecision(projects, projectId) };
  if (chosen?.status === "loading" || own.status === "loading") return { status: "loading" };
  if (own.status === "failed") return own;
  // `null` until its own read starts, the render after the chosen project changed.
  return own.value === null ? { status: "loading" } : { status: "loaded", value: own.value };
}
