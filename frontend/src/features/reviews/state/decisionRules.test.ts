import { describe, expect, it } from "vitest";
import type { Review } from "../../../api/content/reviewDecoders";
import { NO_CHANGED_BUMPS } from "../../versions/merge/versionConfirmation";
import { actionAvailable, actionReady, offeredActions, primaryAction } from "./decisionRules";
import { fictionalBlockedReview, fictionalReview } from "./reviewFixtures";
import { INITIAL_REVIEW_PAGE_STATE, reviewPageReducer } from "./reviewPageState";

const loaded = reviewPageReducer(INITIAL_REVIEW_PAGE_STATE, { type: "headLoaded", head: "h1" });
const acknowledged = reviewPageReducer(loaded, { type: "acknowledgementChanged", acknowledged: true });
const typed = (comment: string, note = "") => ({ comment, note, changeLine: "", bumps: NO_CHANGED_BUMPS });

function inState(state: Review["changeSet"]["state"], overrides: Partial<Review> = {}): Review {
  const review = fictionalReview(overrides);
  return { ...review, changeSet: { ...review.changeSet, state } };
}

describe("decision rules", () => {
  // Spec: 29 Oct review-page finding: an item awaiting this curator's approval leads before merge.
  it("leads with approval while a covered item has no approval, even when self-merge is permitted", () => {
    const ready = fictionalReview();
    const review = fictionalReview({ summary: { ...ready.summary, uncovered: [{ kind: "ontology_module", itemId: "core" }] } });
    expect(actionAvailable("merge", review, loaded)).toBe(true);
    expect(primaryAction(offeredActions(review, true), review, loaded)).toBe("approve");
    // The approval settles coverage; merge becomes the next action without changing its rule.
    expect(primaryAction(offeredActions(ready, true), ready, loaded)).toBe("merge");
  });
  // Spec: reviews.md R-3: a blocked head cannot merge even acknowledged; send-back leads.
  it("leads with send-back and refuses a blocked merge despite acknowledgement", () => {
    const review = fictionalBlockedReview();
    expect(actionAvailable("merge", review, loaded)).toBe(false);
    expect(actionReady("merge", review, acknowledged, typed("Merge", "Acknowledged"))).toBe(false);
    expect(primaryAction(offeredActions(review, true), review, loaded)).toBe("request_changes");
    expect(actionReady("request_changes", review, loaded, typed("Revise the shapes"))).toBe(true);
  });

  // Spec: R-3: the server owns the block, irrespective of displayed findings or their count.
  it("obeys the server's blocked flag rather than inferring it from violations", () => {
    const blocks = fictionalBlockedReview().mergeBlocks;
    const review = fictionalReview({ mergeBlocks: { ...blocks, blocked: false } });
    expect(actionAvailable("merge", review, loaded)).toBe(true);
    expect(primaryAction(offeredActions(review, true), review, loaded)).toBe("merge");
    const nonCurator = fictionalBlockedReview();
    expect(primaryAction([], nonCurator, loaded)).toBeNull();
  });
  it("offers a covering curator every decision and the merge on an open change set", () => {
    expect(offeredActions(fictionalReview(), true)).toEqual(["request_changes", "approve", "merge", "scrap"]);
  });

  it("offers nothing to a caller who curates none of the changed items", () => {
    const review = fictionalReview({ summary: { coverage: [], uncovered: [], callerCovered: [], callerCanMerge: false } });
    expect(offeredActions(review, true)).toEqual([]);
  });

  it("offers resubmit to a contributor when sent back, and only scrap stays available to the curator", () => {
    const review = inState("sent_back");
    expect(offeredActions(review, true)).toEqual(["resubmit", "request_changes", "approve", "scrap"]);
    expect(offeredActions(review, false)).toEqual(["request_changes", "approve", "scrap"]);
    expect(actionAvailable("approve", review, loaded)).toBe(false);
    expect(actionAvailable("request_changes", review, loaded)).toBe(false);
    expect(actionReady("scrap", review, loaded, typed("Out of scope"))).toBe(true);
  });

  it("offers nothing on a merged or scrapped change set", () => {
    expect(offeredActions(inState("merged"), true)).toEqual([]);
    expect(offeredActions(inState("scrapped"), true)).toEqual([]);
  });

  it("needs a reason to request changes, to scrap or to merge, not to approve (FR-VERSION-3)", () => {
    const review = fictionalReview();
    expect(actionReady("request_changes", review, loaded, typed("  "))).toBe(false);
    expect(actionReady("request_changes", review, loaded, typed("Name the source"))).toBe(true);
    expect(actionReady("scrap", review, loaded, typed(""))).toBe(false);
    expect(actionReady("approve", review, loaded, typed(""))).toBe(true);
    expect(actionReady("merge", review, acknowledged, typed("  ", "Checked by hand"))).toBe(false);
    expect(actionReady("merge", review, acknowledged, typed("Renamed on purpose", "Checked by hand"))).toBe(true);
  });

  it("starts a merge only when the caller can merge this head, and sends it only acknowledged with a note", () => {
    const review = fictionalReview();
    expect(actionAvailable("merge", review, loaded)).toBe(true);
    expect(actionReady("merge", review, loaded, typed("Renamed on purpose", "Checked by hand"))).toBe(false);
    expect(actionReady("merge", review, acknowledged, typed("Renamed on purpose", ""))).toBe(false);
    expect(actionReady("merge", review, acknowledged, typed("Renamed on purpose", "Checked by hand"))).toBe(true);

    const waiting = fictionalReview({ summary: { ...review.summary, callerCanMerge: false } });
    expect(actionAvailable("merge", waiting, acknowledged)).toBe(false);
    expect(actionAvailable("merge", fictionalReview({ head: "h2" }), acknowledged)).toBe(false);
  });

  it("weights merge once possible, else approve, and resubmit when sent back", () => {
    const review = fictionalReview();
    expect(primaryAction(offeredActions(review, true), review, loaded)).toBe("merge");
    const waiting = fictionalReview({ summary: { ...review.summary, callerCanMerge: false } });
    expect(primaryAction(offeredActions(waiting, true), waiting, loaded)).toBe("approve");
    const sentBack = inState("sent_back");
    expect(primaryAction(offeredActions(sentBack, true), sentBack, loaded)).toBe("resubmit");
  });
});
