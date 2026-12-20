import { useCallback } from "react";
import type { Decision } from "../../../../api/access/decisions";
import type { ThreadBindings } from "../../../../api/threads/liveMessages";
import { itemIdOf } from "../../../../api/content/processDefinitions";
import { listWorkflows } from "../../../../api/content/workflowsApi";
import { contentBindings, readStartDecision } from "../../../../api/threads/startDecisionApi";
import { readStartHold, type StartHold } from "../../../../api/threads/startHoldApi";
import { servedProjectDecision, useProjects } from "../../../../projects/projectContext";
import type { UiError } from "../../../../errors/uiError";
import { useLoad, type LoadState } from "../../../../shared/loading/useLoad";

/**
 * Whether the starter may start the chosen Workflow, asked before it starts (Johannes, 12 Nov
 * 10:38 and 17 Nov 09:07): the server's decision on the start and on what the Workflow's steps
 * need of whoever answers them, such as releasing. `clear` where nothing stands in the way,
 * `checking` while that is unknown, `refused` with the decision to show, `held` where the project
 * holds every new Run (V21), `failed` where it couldn't be read. Start waits for `clear`.
 */
export type StartCheck =
  | { readonly status: "clear" }
  | { readonly status: "checking" }
  | { readonly status: "refused"; readonly decision: Decision }
  | { readonly status: "held"; readonly hold: StartHold }
  | { readonly status: "failed"; readonly error: UiError; readonly retry: () => void };

const CLEAR: StartCheck = { status: "clear" };
const CHECKING: StartCheck = { status: "checking" };

/** The check for `workflow` from the server's decision (`null`: not asked yet); a free Thread asks nothing. */
export function startCheck(
  workflow: string | null,
  decision: LoadState<Decision | null>,
  retry: () => void,
): StartCheck {
  return workflow === null ? CLEAR : decisionCheck(decision, retry);
}

/** The check from the server's decision on one start, as read (`null`: not asked yet), such as a fork preview's. */
export function decisionCheck(decision: LoadState<Decision | null>, retry: () => void): StartCheck {
  if (decision.status === "failed") return { status: "failed", error: decision.error, retry };
  if (decision.status === "loading" || decision.value === null) return CHECKING;
  return decision.value.refusal === null ? CLEAR : { status: "refused", decision: decision.value };
}

/**
 * `check` with what holds the project's Runs (`null`: nothing), asked before any start (the image review of 25 Nov,
 * E2-V2): a refusal of the person says first, as they couldn't start even once the hold ends; a read that failed
 * offers to read again.
 */
export function withHold(check: StartCheck, hold: LoadState<StartHold | null>, retry: () => void): StartCheck {
  if (check.status === "refused" || check.status === "failed") return check;
  if (hold.status === "failed") return { status: "failed", error: hold.error, retry };
  if (hold.status === "loading") return CHECKING;
  return hold.value === null ? check : { status: "held", hold: hold.value };
}

/** What holds a new Run in `projectId`, as the start route would refuse one for it; one read for a preparation's checks (`withHold`). */
export function useStartHold(projectId: string) {
  return useLoad(useCallback((signal: AbortSignal) => readStartHold(projectId, signal), [projectId]));
}

/** The check of a start of `workflow` in `projectId` on `bindings`; without bindings yet, still checking. */
export function useStartCheck(projectId: string, bindings: ThreadBindings | null, workflow: string | null): StartCheck {
  const load = useCallback(
    (signal: AbortSignal): Promise<Decision | null> =>
      workflow === null || bindings === null
        ? Promise.resolve(null)
        : readStartDecision(projectId, workflow, bindings, signal),
    [projectId, workflow, bindings],
  );
  const { state, reload } = useLoad(load);
  return startCheck(workflow, state, reload);
}

/** What an entry to a Run of a Workflow offers: a Run with the start route's decision, or none for a retired one (#251). */
export type EntryStart =
  { readonly startsNewWork: true; readonly decision: Decision } | { readonly startsNewWork: false };

/**
 * The start route's decision on a Run of `workflow` from its entry, such as "Start a Run…" on its page (the image
 * review of 25 Nov, E2-V1): of the version its preparation starts, the one of that item in the project's newest
 * content, on that content (Sol's round on de7371b62, S2); where module B's listing says it starts no new work, no
 * decision is read and the entry offers none. `null` while not known, where the newest content has no such Workflow
 * or the read failed: the entry stays offered, and its preparation asks again.
 */
export function useEntryStartDecision(projectId: string, workflow: string): EntryStart | null {
  const load = useCallback(
    async (signal: AbortSignal): Promise<EntryStart | null> => {
      const listing = await listWorkflows(projectId, null, signal);
      const started = listing.workflows.find((candidate) => itemIdOf(candidate.reference) === itemIdOf(workflow));
      if (started === undefined) return null;
      if (!started.startsNewWork) return { startsNewWork: false };
      return {
        startsNewWork: true,
        decision: await readStartDecision(projectId, started.reference, contentBindings(listing.version), signal),
      };
    },
    [projectId, workflow],
  );
  const { state } = useLoad(load);
  return state.status === "loaded" ? state.value : null;
}

/**
 * A free Thread's check (no Workflow chosen in a Run's preparation): the project's served decision on proposing a
 * change, which its start needs (`_start_action`; audit C4); `checking` until the project is read, `failed` with its
 * retry where that read failed.
 */
export function freeStartCheck(
  project: LoadState<unknown> | null,
  decision: Decision | null,
  retry: () => void,
): StartCheck {
  if (project?.status === "failed") return { status: "failed", error: project.error, retry };
  return decisionCheck({ status: "loaded", value: decision }, retry);
}

/** The check of a free Thread's start in `projectId`, from the page's project. */
export function useFreeStartCheck(projectId: string): StartCheck {
  const projects = useProjects();
  const project = projects.selectedProjectId === projectId ? projects.selectedProject : null;
  return freeStartCheck(
    project,
    servedProjectDecision(projects, projectId, "propose_change"),
    projects.refreshSelectedProject,
  );
}
