import { NONE_WAITING, statusForViewer } from "../../../api/threads/statusForViewer";
import { useOpenableProject } from "../../../projects/useOpenableProject";
import { useHeldReviewInbox } from "../../reviews";
import { useHeldProjectList } from "../live/threadLiveContext";
import { RUN_STATE_LABELS, type RunStateLabel } from "../status/runStateLabels";
import { THREAD_DISPLAY_STATUSES } from "../status/threadStatus";

/**
 * The state each open Run's tab marks (IM-SHELL: running, waits for you, failed): what its row in the Runs list shows
 * this person (`statusForViewer`, `RUN_STATE_LABELS`), without the row's "Done until seen". It reads only what the
 * window holds already, the project's followed list and the inbox the top bar counts, and asks for neither. A list
 * that isn't current marks nothing, nor does a project the person can't open now, whose list may still be followed.
 */
export function useRunTabMarks(
  scopeProjectId: string | null,
  threadIds: readonly string[],
): ReadonlyMap<string, RunStateLabel> {
  const projectId = useOpenableProject(scopeProjectId);
  const waiting = useHeldReviewInbox(projectId)?.runsWaitingForYou ?? NONE_WAITING;
  // One text, so the strip is drawn again only when a mark changes, not with every line of the list.
  const statuses = useHeldProjectList(projectId, (list) =>
    threadIds
      .map((threadId) => {
        const line =
          list?.delivery === "following" ? list.threads?.find((run) => run.threadId === threadId) : undefined;
        return line === undefined ? "" : statusForViewer(line, waiting);
      })
      .join(),
  ).split(",");
  const marks = new Map<string, RunStateLabel>();
  for (const [index, threadId] of threadIds.entries()) {
    const status = THREAD_DISPLAY_STATUSES.find((known) => known === statuses[index]);
    const label = status === undefined ? null : RUN_STATE_LABELS[status];
    if (label !== null && label.unseenOnly !== true) marks.set(threadId, label);
  }
  return marks;
}
