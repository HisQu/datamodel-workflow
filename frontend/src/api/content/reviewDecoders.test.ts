import { describe, expect, it } from "vitest";
import { JsonContractError } from "../http/jsonDecoding";
import { readReview } from "./reviewDecoders";

const finding = { focus: "<urn:fictional:Benefice>", rule: null, message: "Name a diocese.", severity: "violation", involved_triples: [] };
const violation = { check_id: "shapes@b", check_title: "Fictional shapes", finding };
function response() {
  return {
    review: {
      change_set: { change_set_id: "cs", project_id: "p", title: "Fictional review", description: "", state: "open", opened_by: "u", opened_at: "now", history: [], origin_thread_entries: [] },
      head: "h1", items: [], checks: null,
    },
    conflict_check: null, decisions: [],
    summary: { coverage: [], uncovered: [], caller_curates: [], caller_covered: [], caller_can_merge: false },
    actions: [{ action: "merge", allowed: false, refusal: "merge_blocked", concern: "prerequisite" }],
    open_findings: { check_run_missing: true, failing_check_ids: [], not_runnable_check_ids: [], conflict_check_missing: true, conflict_finding_count: 0, needs_acknowledgement: true },
    maximum_comment_characters: 10000,
    merge_blocks: { blocked: true, inconsistency_check_ids: ["consistency"], shape_violations: { introduced: [violation], pre_existing: [violation], unlisted_introduced: 3, uncompared_check_ids: ["shapes@1"] } },
  };
}

// Spec: reviews.md R-3 and MergeBlocksBody: decode the server's verdict and full listed finding.
describe("review merge blocks", () => {
  it("keeps introduced and pre-existing violations separate, including focus and omitted count", () => {
    expect(readReview(response()).mergeBlocks).toEqual({
      blocked: true, inconsistencyCheckIds: ["consistency"],
      shapeViolations: {
        introduced: [{ checkId: "shapes@b", checkTitle: "Fictional shapes", finding: { focus: "<urn:fictional:Benefice>", rule: null, message: "Name a diocese.", severity: "violation" } }],
        preExisting: [{ checkId: "shapes@b", checkTitle: "Fictional shapes", finding: { focus: "<urn:fictional:Benefice>", rule: null, message: "Name a diocese.", severity: "violation" } }],
        unlistedIntroduced: 3,
        uncomparedCheckIds: ["shapes@1"],
      },
      maintainedItems: [], maintainedCycle: [], maintainedRebuild: null,
    });
  });

  // Spec: the JSON boundary rejects missing/malformed policy data rather than allowing a merge.
  it.each([
    undefined,
    { ...response().merge_blocks, blocked: "true" },
    { ...response().merge_blocks, inconsistency_check_ids: [3] },
    { ...response().merge_blocks, shape_violations: { introduced: [], pre_existing: [], unlisted_introduced: 1.5, uncompared_check_ids: [] } },
    { ...response().merge_blocks, shape_violations: { ...response().merge_blocks.shape_violations, introduced: [{ ...violation, finding: { ...finding, focus: 7 } }] } },
    { ...response().merge_blocks, shape_violations: { ...response().merge_blocks.shape_violations, introduced: [{ ...violation, finding: { ...finding, severity: "other" } }] } },
  ])("rejects malformed merge blocks (%j)", (merge_blocks) => {
    expect(() => readReview({ ...response(), merge_blocks })).toThrow(JsonContractError);
  });
});
