import type { ChipTone } from "../../../ui/styles/chipStyles";
import type { ThreadDisplayStatus } from "./threadStatus";

/** How one status of module C shows on a Run's badge. */
export interface RunStateLabel {
  /** Its word: `threads.status.<word>.label`. */
  readonly word: ThreadDisplayStatus;
  readonly tone: ChipTone;
  /** Its tone until the viewer opened the Run since it changed (T3 Code's unseen completion). */
  readonly unseenTone?: ChipTone;
  /** A spinner beside the word, while work goes on. */
  readonly spinning?: boolean;
}

/**
 * The one table of Run state labels (Johannes, 4 Nov 23:06 and 23:33: "same nomenclature as T3 code"): for each status
 * module C decides, the word, tone and spinner its badge shows, or `null` where no label shows. Changing the mapping is a
 * change to this table alone; the badge's hover keeps module C's exact explanation, and "Wartet auf …" for another host.
 */
export const RUN_STATE_LABELS: Readonly<Record<ThreadDisplayStatus, RunStateLabel | null>> = {
  input: { word: "input", tone: "info" },
  ready: { word: "input", tone: "info" },
  approval: { word: "input", tone: "info" },
  working: { word: "working", tone: "info", spinning: true },
  waiting: { word: "working", tone: "info" },
  offline: { word: "working", tone: "info" },
  done: { word: "done", tone: "neutral", unseenTone: "success" },
  closed: { word: "done", tone: "neutral", unseenTone: "success" },
  failed: { word: "failed", tone: "danger" },
};
