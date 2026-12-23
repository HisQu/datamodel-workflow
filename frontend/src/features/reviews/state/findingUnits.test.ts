import { describe, expect, it } from "vitest";
import type { ReviewUnit } from "../../../api/content/curationApi";
import type { OpenFindings } from "../../../api/content/reviewDecoders";
import type { OutlineRow } from "../outline/reviewOutline";
import { findingUnits } from "./findingUnits";
import { EX, fictionalReview } from "./reviewFixtures";

function row(
  key: string,
  kind: ReviewUnit["kind"],
  term: string | null = null,
  candidatesToResolve = 0,
  level: OutlineRow["level"] = null,
): OutlineRow {
  const unit: ReviewUnit = {
    key,
    kind,
    digest: key,
    items: [],
    change: null,
    term,
    termKind: null,
    addedTriples: [],
    removedTriples: [],
    addedCount: 0,
    removedCount: 0,
    bulkRefusal: null,
  };
  return {
    key,
    unit,
    group: "terms",
    name: key,
    level,
    candidatesToResolve,
    myMark: "ok",
    markedBy: ["ada"],
    needsMe: false,
  };
}

const ROWS: readonly OutlineRow[] = [
  row("conversation", "conversation"),
  row(`term:${EX}Abbey`, "term", `${EX}Abbey`, 1),
  row(`term:${EX}Monk`, "term", `${EX}Monk`, 0, "conflict"),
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
  return findingUnits(review, ROWS).map((entry) => entry.key);
}

describe("findingUnits (#241: every counted finding shows where it is cleared)", () => {
  it("names the unit of each kind of finding, every unit once", () => {
    const keys = keysFor({
      failingCheckIds: ["shapes@b"],
      uncheckedQuestionIds: ["question@b"],
      conflictFindingCount: 1,
      openCandidateCount: 1,
    });
    // The outline marks Monk "Conflict"; the open duplicate is Abbey's; a question that checks nothing shows its
    // result only in the overview's checks, not at its item.
    expect(keys).toEqual(["conversation", `term:${EX}Abbey`, `term:${EX}Monk`, "check:shapes@b"]);
    // names nothing once nothing is open.
    expect(keysFor({})).toEqual([]);
  });

  it("sends a missing run, or a finding no unit shows, to the overview", () => {
    expect(keysFor({ checkRunMissing: true, conflictCheckMissing: true })).toEqual(["conversation"]);
    expect(keysFor({ notRunnableCheckIds: ["gone@b"] })).toEqual(["conversation"]);
  });

  // Spec: the bar names what the outline marks (8 Dec walk: "2 findings … petitioner" beside three sections marked
  // "Conflict", two of them items that rely on the term).
  it("names every section the outline marks as a conflict, the items that rely on a term included", () => {
    const review = fictionalReview({ openFindings: { ...NOTHING_OPEN, conflictFindingCount: 2 } });
    const rows = [
      ...ROWS,
      row("affected:example", "affected", null, 0, "conflict"),
      row(`term:${EX}Grange`, "term", `${EX}Grange`, 0, "check"),
    ];
    expect(findingUnits(review, rows).map((entry) => entry.key)).toEqual([`term:${EX}Monk`, "affected:example"]);
  });
});
