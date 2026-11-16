import { useCallback } from "react";
import type { Decision } from "../../../api/access/decisions";
import { processTerm } from "../../../api/content/processTerms";
import { listWorkflowsThatGive } from "../../../api/content/workflowsApi";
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

/** The starter's releasing: their decision, `loading` while the chosen project's decisions load,
 * `unknown` beside the chosen project, where none is known and the server asks when the release runs. */
export type StarterRelease = Decision | "loading" | "unknown";

const CLEAR: ReleaseStartCheck = { status: "clear" };
const CHECKING: ReleaseStartCheck = { status: "checking" };

/** The check for `workflow`, from the starter's releasing and the Workflows that give a release (`null`: not asked). */
export function releaseStartCheck(
  workflow: string | null,
  release: StarterRelease,
  giving: LoadState<ReadonlySet<string> | null>,
  retry: () => void,
): ReleaseStartCheck {
  if (workflow === null) return CLEAR;
  if (release === "loading") return CHECKING;
  if (release === "unknown" || release.refusal === null) return CLEAR;
  if (giving.status === "failed") return { status: "failed", error: giving.error, retry };
  if (giving.status === "loading" || giving.value === null) return CHECKING;
  return giving.value.has(workflow) ? { status: "refused", decision: release } : CLEAR;
}

/**
 * The release check of a start in `projectId` at `contentVersion`. Whether a Workflow gives a
 * release is module B's answer from its outputs, whatever it starts from: one that needs a
 * document gives a release as much as one that needs nothing.
 */
export function useReleaseStartCheck(projectId: string, contentVersion: string | null, workflow: string | null): ReleaseStartCheck {
  const projects = useProjects();
  const release = starterRelease(projects, projectId);
  const refused = typeof release !== "string" && release.refusal !== null;
  // Only someone who may not release needs to know which Workflows give a release.
  const load = useCallback(
    (signal: AbortSignal): Promise<ReadonlySet<string> | null> =>
      !refused || contentVersion === null ? Promise.resolve(null) : listWorkflowsThatGive(projectId, contentVersion, RELEASE_TYPE, signal),
    [projectId, contentVersion, refused],
  );
  const { state, reload } = useLoad(load);
  return releaseStartCheck(workflow, release, state, reload);
}

function starterRelease(projects: ProjectContextValue, projectId: string): StarterRelease {
  const chosen = projects.selectedProjectId === projectId ? projects.selectedProject : null;
  if (chosen?.status === "loading") return "loading";
  return chosen?.status === "loaded" ? releaseDecision(projects, projectId) : "unknown";
}
