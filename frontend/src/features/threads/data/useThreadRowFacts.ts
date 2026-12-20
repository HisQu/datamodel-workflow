import { statusForViewer } from "../../../api/threads/statusForViewer";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import type { ThreadDisplayStatus } from "../status/threadStatus";
import { useReadUpTo } from "./readMarks";

export interface ThreadRowFacts {
  readonly status: ThreadDisplayStatus;
  readonly lastEntryNumber: number;
  readonly unread: boolean;
}

const NONE_WAITING: ReadonlySet<string> = new Set();

/**
 * A row of the Thread list: its status and unread marker come with the list line (Q-61),
 * which the project feed keeps current (Q-62), so a row reads nothing of its own. Its status
 * is the one module C serves this person (`statusForViewer`; `runsWaitingForYou`, their inbox's).
 */
export function useThreadRowFacts(
  summary: ThreadSummary,
  runsWaitingForYou: ReadonlySet<string> = NONE_WAITING,
): ThreadRowFacts {
  const readUpTo = useReadUpTo(summary.threadId);
  return {
    status: statusForViewer(summary, runsWaitingForYou),
    lastEntryNumber: summary.lastEntryNumber,
    unread: readUpTo === null || readUpTo < summary.lastEntryNumber,
  };
}
