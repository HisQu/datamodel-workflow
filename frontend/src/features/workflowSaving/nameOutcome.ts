import type { WorkflowSummary } from "../../api/content/workflowsApi";
import type { LoadState } from "../../shared/loading/useLoad";

/** What Content answered for a name: the Workflow a save under it continues, or none (`named`, WN-4). */
export interface NameAnswer {
  readonly name: string;
  readonly held: WorkflowSummary | null;
}

/**
 * What Save does with the name typed (review of E3 round 3): it adds a new Workflow, or continues
 * the one Content finds under the name (WN-3a), said before Save; until Content answered for this
 * very name, or where it couldn't, Save waits.
 */
export type NameOutcome =
  | { readonly kind: "unnamed" }
  | { readonly kind: "asking" }
  | { readonly kind: "failed" }
  | { readonly kind: "new" }
  | { readonly kind: "continues"; readonly held: WorkflowSummary };

export function nameOutcome(name: string, answer: LoadState<NameAnswer>): NameOutcome {
  const asked = name.trim();
  if (asked === "") return { kind: "unnamed" };
  if (answer.status === "failed") return { kind: "failed" };
  if (answer.status === "loading" || answer.value.name !== asked) return { kind: "asking" };
  return answer.value.held === null ? { kind: "new" } : { kind: "continues", held: answer.value.held };
}

/** Save may propose once the outcome is said. */
export function savesKnown(outcome: NameOutcome): boolean {
  return outcome.kind === "new" || outcome.kind === "continues";
}
