import type { ThreadDisplayStatus } from "./liveMessages";
import type { ThreadSummary } from "./threadDecoders";

/** No Run waits for the person: before their inbox is read, or outside a project. */
export const NONE_WAITING: ReadonlySet<string> = new Set();

/**
 * The status a Run shows this person, joined from two facts module C serves (WEB-1): its list line's
 * `waited_on_status` while the person's review inbox names it among `runsWaitingForYou`, its `display_status`
 * otherwise. The one place the web app joins them; it decides nothing (`threads/domain/viewer_waits.py` does).
 */
export function statusForViewer(summary: ThreadSummary, runsWaitingForYou: ReadonlySet<string>): ThreadDisplayStatus {
  const { projection } = summary;
  return runsWaitingForYou.has(summary.threadId) ? projection.waited_on_status : projection.display_status;
}
