import type { components } from "../api/schema.generated";
import { projection, reference } from "./modelReview.testSupport";

export function mergeReady(ref = reference): components["schemas"]["ModelMergeReady"] {
  return {
    status: "ready", reference: ref, review_sha256: projection(ref).review_sha256,
    patch: { applied_decision_count: 1, entity_mappings: {}, added_entities: [], rejected_entities: [],
      staged_additions_count: 0, staged_removals_count: 0, staged_additions: [], staged_removals: [],
      staged_additions_by_document: {}, staged_removals_by_document: {} },
    conflicts: [], proposal: { ...projection(ref).proposal, summary: "Authored merge draft", tbox: "Mapped owned TBox" },
    proposal_sha256: "2".repeat(64), abox_dropped_triples: 2,
    abox_dropped_subjects: ["urn:dropped"], abox_transform_skipped: true,
  };
}

export function deferredResponse() {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>(complete => { resolve = complete; });
  return { promise, resolve };
}
