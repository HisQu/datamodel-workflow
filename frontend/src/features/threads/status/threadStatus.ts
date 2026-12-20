import type { ThreadDisplayStatus } from "../../../api/threads/liveMessages";

/**
 * One status per Thread, as the Thread list and the page header show it (FR-UI-3; T3 Code's
 * Thread list shows one badge per Thread, `pingdotgg/t3code`). Module C decides it and sends it
 * with every list line, overview and live state (`projection.display_status`, W-22); the web app
 * only words it (F54): Working, Pending approval, Input, Failed and Completed as T3 Code names
 * them; Waiting and Closed are DMW's own. Whether a Run is connected is no status: its
 * `ThreadState`, shown by `ThreadConnectionSign` (Johannes, 4 Nov 09:28).
 */
export type { ThreadDisplayStatus };

export const THREAD_DISPLAY_STATUSES: readonly ThreadDisplayStatus[] = [
  "closed",
  "working",
  "waiting",
  "offline",
  "approval",
  "input",
  "ready",
  "failed",
  "done",
];
