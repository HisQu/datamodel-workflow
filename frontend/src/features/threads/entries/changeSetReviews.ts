import type { ThreadEntry } from "../../../api/threads/liveMessages";
import { reviewedChangeSetOf, reviewedInputOf } from "./humanStepResponse";

/**
 * By change set: the entry of the last person step that reviews it among a Run's entries. The review draws the change
 * set, so a step that made or changed it before shows one line linking there (usability round 6: drawn once).
 */
export function changeSetReviews(entries: readonly ThreadEntry[]): ReadonlyMap<string, number> {
  const reviews = new Map<string, number>();
  for (const entry of entries) {
    if (entry.payload.kind !== "human_step_requested") continue;
    // A curator's change set review (`review_change_set`, the library's "Review the change"), or a review of a step's
    // output that is a change set (Sol r1 S1).
    const reviewed = reviewedInputOf(entry.payload)?.value;
    const changeSet = reviewedChangeSetOf(entry.payload) ?? (reviewed?.output_kind === "change_set" ? reviewed.change_set_id : null);
    if (changeSet !== null) reviews.set(changeSet, entry.number);
  }
  return reviews;
}

/** A step's output that made a change set: its entry, the revision it recorded and the collection it changes. */
export interface ChangeSetOutput {
  readonly entry: number;
  readonly head: string;
  readonly collection: "project_content" | "corpus";
}

/**
 * By change set: the newest step output among a Run's entries that made it. With no later review, it draws the change
 * set, so an earlier step's output of it shows one line linking there (Johannes, 19 Nov 09:44: "there is still
 * redundant stuff in the run threads views"). A corpus import's proposal is one too, so its merge line links to it.
 */
export function changeSetOutputs(entries: readonly ThreadEntry[]): ReadonlyMap<string, ChangeSetOutput> {
  const outputs = new Map<string, ChangeSetOutput>();
  for (const entry of entries) {
    const payload = entry.payload;
    if (payload.kind === "step_output" && payload.output.output_kind === "change_set") {
      outputs.set(payload.output.change_set_id, { entry: entry.number, head: payload.output.head, collection: payload.output.collection ?? "project_content" });
    }
  }
  return outputs;
}
