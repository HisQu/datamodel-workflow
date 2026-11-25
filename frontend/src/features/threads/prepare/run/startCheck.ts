import { useCallback } from "react";
import type { Decision } from "../../../../api/access/decisions";
import type { ThreadBindings } from "../../../../api/threads/liveMessages";
import { readStartDecision } from "../../../../api/threads/startDecisionApi";
import { servedProjectDecision, useProjects } from "../../../../projects/projectContext";
import type { UiError } from "../../../../errors/uiError";
import { useLoad, type LoadState } from "../../../../shared/loading/useLoad";

/**
 * Whether the starter may start the chosen Workflow, asked before it starts (Johannes, 12 Nov
 * 10:38 and 17 Nov 09:07): the server's decision on the start and on what the Workflow's steps
 * need of whoever answers them, such as releasing; for a free Thread, the project's served decision on
 * proposing a change, which its start needs (`_start_action`). `clear` where nothing stands in the way,
 * `checking` while that is unknown, `refused` with the decision to show, `failed` where it
 * couldn't be read. Start waits for `clear`.
 */
export type StartCheck =
  | { readonly status: "clear" }
  | { readonly status: "checking" }
  | { readonly status: "refused"; readonly decision: Decision }
  | { readonly status: "failed"; readonly error: UiError; readonly retry: () => void };

const CLEAR: StartCheck = { status: "clear" };
const CHECKING: StartCheck = { status: "checking" };

/** A decision as read (`null`: not asked yet), and how to read it again. */
export interface AskedDecision {
  readonly state: LoadState<Decision | null>;
  readonly retry: () => void;
}

/** The check for `workflow` from the server's decision on its start; a free Thread's from `freeStart`, the project's
 * decision on proposing a change. */
export function startCheck(workflow: string | null, workflowStart: AskedDecision, freeStart: AskedDecision): StartCheck {
  const asked = workflow === null ? freeStart : workflowStart;
  return decisionCheck(asked.state, asked.retry);
}

/** The check from the server's decision on one start, as read (`null`: not asked yet), such as a fork preview's. */
export function decisionCheck(decision: LoadState<Decision | null>, retry: () => void): StartCheck {
  if (decision.status === "failed") return { status: "failed", error: decision.error, retry };
  if (decision.status === "loading" || decision.value === null) return CHECKING;
  return decision.value.refusal === null ? CLEAR : { status: "refused", decision: decision.value };
}

/** The check of a start of `workflow` in `projectId` on `bindings`; without bindings yet, still checking. */
export function useStartCheck(projectId: string, bindings: ThreadBindings | null, workflow: string | null): StartCheck {
  const load = useCallback(
    (signal: AbortSignal): Promise<Decision | null> => (workflow === null || bindings === null ? Promise.resolve(null) : readStartDecision(projectId, workflow, bindings, signal)),
    [projectId, workflow, bindings],
  );
  const { state, reload } = useLoad(load);
  const projects = useProjects();
  // The project's own read failed: the free start says so, with the project's retry, rather than checking for ever.
  const overview = projects.selectedProjectId === projectId ? projects.selectedProject : null;
  const free: LoadState<Decision | null> = overview?.status === "failed" ? overview : { status: "loaded", value: servedProjectDecision(projects, projectId, "propose_change") };
  return startCheck(workflow, { state, retry: reload }, { state: free, retry: projects.refreshSelectedProject });
}
