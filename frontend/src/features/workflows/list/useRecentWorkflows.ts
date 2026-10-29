import { useCallback, useEffect } from "react";
import { listRecentWorkflows } from "../../../api/threads/threadsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { onThreadListChanged } from "../../threads/data/threadListEvents";
import { RECENT_LIMIT } from "./workflowGroups";

const NONE: readonly string[] = [];

/**
 * The item IDs of the Workflows started most recently in the project, newest first, as module C
 * reads them (F123). Read again when the project's Threads change, here or in another tab, and
 * on focus, as the Thread list is (`useProjectThreads`). Until read, or if the read fails, none:
 * a Workflow list never waits for them.
 */
export function useRecentWorkflows(projectId: string): readonly string[] {
  const load = useCallback((signal: AbortSignal) => listRecentWorkflows(projectId, RECENT_LIMIT, signal), [projectId]);
  const { state, refresh } = useLoad(load);
  useEffect(() => {
    const unsubscribe = onThreadListChanged(refresh);
    window.addEventListener("focus", refresh);
    return () => {
      unsubscribe();
      window.removeEventListener("focus", refresh);
    };
  }, [refresh]);
  return state.status === "loaded" ? state.value : NONE;
}
