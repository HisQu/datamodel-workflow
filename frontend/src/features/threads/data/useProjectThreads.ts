import { useCallback, useEffect } from "react";
import { listThreads, THREAD_LIST_LIMIT } from "../../../api/threads/threadsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";
import { shownThreads } from "../list/projectThreads";
import { shownRunsOfWorkflow } from "../list/workflowRuns";
import { useLiveProject } from "../live/threadLiveContext";
import { onThreadListChanged } from "./threadListEvents";

export interface ProjectThreads {
  readonly state: LoadState<readonly ThreadSummary[]>;
  readonly reload: () => void;
}

/**
 * A project's Threads, each with its status (Q-61), kept current by the project feed of the
 * live socket (Q-62). The list is read over HTTP first, and again on focus or after a start
 * or fork in this tab while the socket's list is not current (socket down or refused). With
 * `workflow`, one version of a Workflow, only the Runs that follow it now (#192).
 */
export function useProjectThreads(projectId: string, workflow: string | null = null): ProjectThreads {
  const load = useCallback((signal: AbortSignal) => listThreads(projectId, signal, workflow), [projectId, workflow]);
  const { state, reload, refresh, poll } = useLoad(load);
  const followed = useLiveProject(projectId, THREAD_LIST_LIMIT);
  const following = followed?.delivery === "following";

  useEffect(() => {
    if (following) {
      return undefined;
    }
    const unsubscribe = onThreadListChanged(refresh);
    // Coming back to the window asks for nothing: a failed reading takes no open dialog of a row.
    window.addEventListener("focus", poll);
    return () => {
      unsubscribe();
      window.removeEventListener("focus", poll);
    };
  }, [following, refresh, poll]);

  // The server refused the project over the socket: the list read before goes at once, whatever reading it again says.
  const refused = followed?.delivery === "refused";
  useEffect(() => {
    if (refused) reload();
  }, [refused, reload]);

  const read = state.status === "loaded" ? state.value : null;
  const threads =
    workflow === null ? shownThreads(read, followed) : shownRunsOfWorkflow(read, followed, workflow, THREAD_LIST_LIMIT);
  return { state: threads === null ? state : { status: "loaded", value: threads }, reload };
}
