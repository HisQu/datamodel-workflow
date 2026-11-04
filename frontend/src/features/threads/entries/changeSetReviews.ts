import type { ThreadEntry } from "../../../api/threads/liveMessages";
import { reviewedInputOf } from "./humanStepResponse";

/**
 * By change set: the entry of the last person step that reviews it among a Run's entries. The review draws the change
 * set, so a step that made or changed it before shows one line linking there (usability round 6: drawn once).
 */
export function changeSetReviews(entries: readonly ThreadEntry[]): ReadonlyMap<string, number> {
  const reviews = new Map<string, number>();
  for (const entry of entries) {
    if (entry.payload.kind !== "human_step_requested") continue;
    const reviewed = reviewedInputOf(entry.payload)?.value;
    if (reviewed?.output_kind === "change_set") reviews.set(reviewed.change_set_id, entry.number);
  }
  return reviews;
}
