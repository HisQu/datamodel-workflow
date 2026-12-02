import { describe, expect, it } from "vitest";
import type { ReviewUnit } from "../../../api/content/curationApi";
import type { OpenFindings } from "../../../api/content/reviewDecoders";
import type { OutlineRow } from "../outline/reviewOutline";
import { findingUnits } from "./findingUnits";
import { EX, fictionalReview, termUsedFinding } from "./reviewFixtures";
import { blockingCount } from "./reviewPageState";

function row(key: string, kind: ReviewUnit["kind"], term: string | null = null, candidatesToResolve = 0): OutlineRow {
  const unit: ReviewUnit = { key, kind, digest: key, items: [], change: null, term, termKind: null, addedTriples: [], removedTriples: [], addedCount: 0, removedCount: 0, bulkRefusal: null };
  return { key, unit, group: "terms", name: key, level: null, candidatesToResolve, myMark: "ok", markedBy: ["ada"], needsMe: false };
}

const ROWS: readonly OutlineRow[] = [
  row("conversation", "conversation"),
  row(`term:${EX}Abbey`, "term", `${EX}Abbey`, 1),
  row(`term:${EX}Monk`, "term", `${EX}Monk`),
  row("item:question", "item"),
  row("check:shapes@b", "check"),
];

const NOTHING_OPEN: OpenFindings = {
  checkRunMissing: false,
  failingCheckIds: [],
  notRunnableCheckIds: [],
  conflictCheckMissing: false,
  conflictFindingCount: 0,
  openCandidateCount: 0,
  uncheckedQuestionIds: [],
  needsAcknowledgement: false,
};

function keysFor(open: Partial<OpenFindings>) {
  const review = fictionalReview({ openFindings: { ...NOTHING_OPEN, ...open } });
  return { count: blockingCount(review), keys: findingUnits(review, ROWS).map((entry) => entry.key) };
}

describe("findingUnits (#241: every counted finding shows where it is cleared)", () => {
  it("names the unit of each kind of finding, every unit once", () => {
    const { count, keys } = keysFor({ failingCheckIds: ["shapes@b"], uncheckedQuestionIds: ["question@b"], conflictFindingCount: 1, openCandidateCount: 1 });
    expect(count).toBe(4);
    // The fixture's conflict is about Monk; the open duplicate is Abbey's; a question that checks nothing shows its
    // result only in the overview's checks, not at its item.
    expect(keys).toEqual(["conversation", `term:${EX}Abbey`, `term:${EX}Monk`, "check:shapes@b"]);
  });

  it("sends a missing run, or a finding no unit shows, to the overview", () => {
    expect(keysFor({ checkRunMissing: true, conflictCheckMissing: true })).toEqual({ count: 2, keys: ["conversation"] });
    expect(keysFor({ notRunnableCheckIds: ["gone@b"] }).keys).toEqual(["conversation"]);
  });

  it("names a conflict about an item outside the change set at that item's unit", () => {
    const review = fictionalReview({
      openFindings: { ...NOTHING_OPEN, conflictFindingCount: 1 },
      conflictCheck: { conflictCheckId: "c", rulesVersion: "r", baseChecked: true, counts: { conflict: 1, check: 0, info: 0 }, findings: [{ ...termUsedFinding("example", "conflict"), term: null }], termLabels: {}, dependents: [], maintainOffers: [] },
    });
    expect(findingUnits(review, [...ROWS, row("affected:example", "affected")]).map((entry) => entry.key)).toEqual(["affected:example"]);
  });

  it("names nothing once nothing is open", () => {
    expect(keysFor({})).toEqual({ count: 0, keys: [] });
  });
});
