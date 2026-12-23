import { describe, expect, it } from "vitest";
import { JsonContractError } from "../http/jsonDecoding";
import { readReview } from "./reviewDecoders";

const finding = {
  focus: "<urn:fictional:Benefice>",
  rule: null,
  message: "Name a diocese.",
  severity: "violation",
  involved_triples: [],
};
const violation = { check_id: "shapes@b", check_title: "Fictional shapes", finding };
const warning = { ...violation, finding: { ...finding, severity: "warning" } };
function response() {
  return {
    review: {
      diff_base: "compared-with",
      change_set: {
        change_set_id: "cs",
        base_commit: "opened-on",
        project_id: "p",
        title: "Fictional review",
        description: "",
        state: "open",
        opened_by: "u",
        opened_at: "now",
        history: [],
        origin_thread_entries: [],
      },
      head: "h1",
      items: [],
      checks: null,
    },
    conflict_check: null,
    decisions: [],
    summary: {
      coverage: [],
      uncovered: [],
      caller_curates: [],
      caller_covered: [],
      caller_can_merge: false,
      caller_own_work: [],
    },
    actions: [{ action: "merge", allowed: false, refusal: "merge_blocked", concern: "prerequisite" }],
    open_findings: {
      check_run_missing: true,
      failing_check_ids: [],
      not_runnable_check_ids: [],
      conflict_check_missing: true,
      conflict_finding_count: 0,
      needs_acknowledgement: true,
    },
    maximum_comment_characters: 10000,
    merge_blocks: {
      blocked: true,
      unchecked: false,
      inconsistency_check_ids: ["consistency"],
      remedies: { inconsistency: ["request_changes", "rerun_conflict_check"] },
      shape_violations: {
        introduced: [violation],
        pre_existing: [violation],
        unlisted_introduced: 3,
        uncompared_check_ids: ["shapes@1"],
        non_blocking: { introduced: [warning], pre_existing: [], unlisted_introduced: 0, uncompared_check_ids: [] },
      },
    },
    open_decisions: { next_step: "blocked", approval_items: [{ kind: "workflow", item_id: "w" }] },
  };
}

// Spec: reviews.md R-3 and MergeBlocksBody: decode the server's verdict and full listed finding. Real decoder; the
// response is a double of the server's body.
describe("review merge blocks", () => {
  // Spec: 3 Dec 12:05: the warnings and infos come split by the same rule, beside the violations.
  it("keeps introduced and pre-existing violations separate, including focus and omitted count, and the warnings beside them", () => {
    expect(readReview(response()).mergeBlocks).toEqual({
      blocked: true,
      unchecked: false,
      inconsistencyCheckIds: ["consistency"],
      contradictingItems: [],
      shapeViolations: {
        introduced: [
          {
            checkId: "shapes@b",
            checkTitle: "Fictional shapes",
            finding: {
              focus: "<urn:fictional:Benefice>",
              rule: null,
              message: "Name a diocese.",
              severity: "violation",
            },
          },
        ],
        preExisting: [
          {
            checkId: "shapes@b",
            checkTitle: "Fictional shapes",
            finding: {
              focus: "<urn:fictional:Benefice>",
              rule: null,
              message: "Name a diocese.",
              severity: "violation",
            },
          },
        ],
        upstream: [],
        unlistedIntroduced: 3,
        uncomparedCheckIds: ["shapes@1"],
        nonBlocking: {
          introduced: [
            {
              checkId: "shapes@b",
              checkTitle: "Fictional shapes",
              finding: {
                focus: "<urn:fictional:Benefice>",
                rule: null,
                message: "Name a diocese.",
                severity: "warning",
              },
            },
          ],
          preExisting: [],
          upstream: [],
          unlistedIntroduced: 0,
          uncomparedCheckIds: [],
        },
      },
      maintainedItems: [],
      maintainedCycle: [],
      maintainedRebuild: null,
      documentView: [],
      documentViewUpdate: null,
      remedies: { inconsistency: ["request_changes", "rerun_conflict_check"] },
    });
  });

  // Spec: the JSON boundary rejects missing/malformed policy data rather than allowing a merge.
  it.each([
    undefined,
    { ...response().merge_blocks, blocked: "true" },
    { ...response().merge_blocks, inconsistency_check_ids: [3] },
    { ...response().merge_blocks, remedies: { inconsistency: ["merge_anyway"] } },
    {
      ...response().merge_blocks,
      shape_violations: { ...response().merge_blocks.shape_violations, unlisted_introduced: 1.5 },
    },
    {
      ...response().merge_blocks,
      shape_violations: { ...response().merge_blocks.shape_violations, non_blocking: undefined },
    },
    {
      ...response().merge_blocks,
      shape_violations: {
        ...response().merge_blocks.shape_violations,
        introduced: [{ ...violation, finding: { ...finding, focus: 7 } }],
      },
    },
    {
      ...response().merge_blocks,
      shape_violations: {
        ...response().merge_blocks.shape_violations,
        introduced: [{ ...violation, finding: { ...finding, severity: "other" } }],
      },
    },
  ])("rejects malformed merge blocks (%j)", (merge_blocks) => {
    expect(() => readReview({ ...response(), merge_blocks })).toThrow(JsonContractError);
  });
});

// #247: a conflict check from a server before results were read with it has no dependents.
describe("review conflict check dependents", () => {
  const check = {
    conflict_check_id: "c",
    version: "v",
    base_commit: "b",
    ran_at: "t",
    rules_version: "default@1",
    base_checked: true,
    counts: { conflict: 0, check: 0, info: 0 },
    term_changes: [],
    findings: [],
  };
  const dependent = {
    level: "conflict",
    module: "data",
    kind: "result",
    identifier: "thread#7",
    document: "doc@1",
    term: "urn:fictional:Benefice",
    term_change_kinds: ["removed"],
    renamed_to: null,
  };

  it("reads an older body without dependents as none", () => {
    expect(readReview({ ...response(), conflict_check: check }).conflictCheck?.dependents).toEqual([]);
  });

  it("reads the dependents a body carries and rejects malformed ones", () => {
    expect(
      readReview({
        ...response(),
        conflict_check: { ...check, dependents: [dependent] },
      }).conflictCheck?.dependents.map((d) => d.identifier),
    ).toEqual(["thread#7"]);
    expect(() =>
      readReview({ ...response(), conflict_check: { ...check, dependents: [{ ...dependent, level: "severe" }] } }),
    ).toThrow(JsonContractError);
  });
});

// Review round 2: after an update from main the review compares with a later version than the change set was opened on.
it("reads the version the review compares with, not the one the change set was opened on", () => {
  expect(readReview(response()).diffBase).toBe("compared-with");
});
