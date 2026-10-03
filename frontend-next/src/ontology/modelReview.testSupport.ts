import type { components } from "../api/schema.generated";
import { reviewRow } from "./review/reviewFixtures";
type Ref = components["schemas"]["ArtifactRef"];
type Ready = components["schemas"]["ModelReviewReady"];

export const reference: Ref = {
  producer_id: "model", kind: "model", sha256: "a".repeat(64),
  origin: { thread_id: "thread", attempt_id: "attempt", item_id: "item", stage_id: "model", sha256: "a".repeat(64) },
};

export function projection(ref = reference): Ready {
  const graph: Ready["graph"] = {
    sha256: "c".repeat(64), content: "<urn:subject> <urn:predicate> <urn:object> .", warnings: [],
    entities: { classes: [], objectProperties: [], dataProperties: [], annotationProperties: [] },
  };
  return {
    reference: ref, status: "ready", comparison: null,
    report: { valid: true, issues: [] }, check_evidence: null,
    proposal: { summary: "Exact frozen model", tbox: "Recorded snippet", abox: "Recorded instances", shapes: "Recorded shapes", queries: [{ question_id: "q1", query: "ASK { ?s ?p ?o }" }] },
    snapshot: { kind: "snapshot", commit_sha: "b".repeat(40), closure_sha256: "b".repeat(64) },
    review_sha256: "1".repeat(64), target_documents: [{ id: "core.ttl", label: "Core", filename: "core.ttl" }],
    target_module_id: "core", target_module_path: "core.ttl", owned_namespaces: ["urn:owned:"],
    plan_availability: "available", plan: {
      reference: { producer_id: "plan", kind: "plan", sha256: "d".repeat(64) },
      proposal: { summary: "Bound plan", questions: [{ id: "q1", question: "Who is named?", rationale: "Exact source", scope: "document" }], unresolved: [] },
    },
    base_cqs: [], graph, snippet: graph, rows: [reviewRow()],
    files: [
      { path: "core.ttl", kind: "tbox", editable: true, before_content: "Original owned source", after_content: "Changed owned source", before_sha256: "e".repeat(64), after_sha256: "f".repeat(64) },
      { path: "imports/foundation.ttl", kind: "tbox", editable: false, before_content: "Unchanged import", after_content: "Unchanged import", before_sha256: "e".repeat(64), after_sha256: "e".repeat(64) },
    ],
    tbox_additions_nt: "Actual additions", tbox_removals_nt: "Actual removals",
    shape_additions_nt: "", shape_removals_nt: "",
  };
}
