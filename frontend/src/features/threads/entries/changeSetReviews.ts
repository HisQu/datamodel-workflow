import type { ThreadEntry } from "../../../api/threads/liveMessages";

/** By change set: the entry of the person step that reviews it (scaffold: none yet). */
export function changeSetReviews(_entries: readonly ThreadEntry[]): ReadonlyMap<string, number> {
  return new Map();
}
