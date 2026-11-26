import { describe, expect, it } from "vitest";
import type { Review } from "../../../api/content/reviewDecoders";
import { NO_CHANGED_BUMPS } from "../../versions/merge/versionConfirmation";
import { actionAvailable, actionReady, curatesNone, offeredActions, primaryAction } from "./decisionRules";
import { fictionalBlockedReview, fictionalReview, servedActions } from "./reviewFixtures";
import { INITIAL_REVIEW_PAGE_STATE, reviewPageReducer } from "./reviewPageState";

const loaded = reviewPageReducer(INITIAL_REVIEW_PAGE_STATE, { type: "headLoaded", head: "h1" });
const acknowledged = reviewPageReducer(loaded, { type: "acknowledgementChanged", acknowledged: true });
const typed = (comment: string, note = "") => ({ comment, note, changeLine: "", bumps: NO_CHANGED_BUMPS });
const STATE = "change_set_state" as const;

function sentBack(mayPropose: boolean): Review {
  const review = fictionalReview({
    actions: servedActions({ approve: STATE, request_changes: STATE, merge: STATE, resubmit: mayPropose ? null : "missing_permission" }),
  });
  return { ...review, changeSet: { ...review.changeSet, state: "sent_back" } };
}

describe("decision rules", () => {
  // Spec: 29 Oct review-page finding: an item awaiting this curator's approval leads before merge.
  it("leads with approval while a covered item has no approval, even when self-merge is permitted", () => {
    const ready = fictionalReview();
    const review = fictionalReview({ summary: { ...ready.summary, uncovered: [{ kind: "ontology_module", itemId: "core" }] } });
    expect(actionAvailable("merge", review, loaded)).toBe(true);
    expect(primaryAction(offeredActions(review), review, loaded, 0)).toBe("approve");
    // The approval settles coverage; merge becomes the next action without changing its rule.
    expect(primaryAction(offeredActions(ready), ready, loaded, 0)).toBe("merge");
  });
  // Spec: Johannes, 4 Nov 19:22, of Daniel on live: "he didn't get guided clearly": with 12 open decisions, merge was the
  // primary action. While decisions are open, the next open decision leads (the bar's "Next open"), no decision does.
  it("names no decision primary while decisions are open, and merge again once none is", () => {
    const ready = fictionalReview();
    expect(primaryAction(offeredActions(ready), ready, loaded, 12)).toBeNull();
    expect(primaryAction(offeredActions(ready), ready, loaded, 0)).toBe("merge");
    expect(actionAvailable("merge", ready, loaded)).toBe(true);
  });
  // Spec: reviews.md R-3: a blocked head cannot merge even acknowledged; send-back leads.
  it("leads with send-back and refuses a blocked merge despite acknowledgement", () => {
    const review = fictionalBlockedReview();
    expect(offeredActions(review)).toContain("merge");
    expect(actionAvailable("merge", review, loaded)).toBe(false);
    expect(actionReady("merge", review, acknowledged, typed("Merge", "Acknowledged"))).toBe(false);
    expect(primaryAction(offeredActions(review), review, loaded, 0)).toBe("request_changes");
    expect(actionReady("request_changes", review, loaded, typed("Revise the shapes"))).toBe(true);
  });

  // Spec: R-3: the server owns the block, irrespective of displayed findings or their count.
  it("obeys the server's decision rather than inferring it from violations", () => {
    const blocks = fictionalBlockedReview().mergeBlocks;
    const review = fictionalReview({ mergeBlocks: { ...blocks, blocked: false } });
    expect(actionAvailable("merge", review, loaded)).toBe(true);
    expect(primaryAction(offeredActions(review), review, loaded, 0)).toBe("merge");
    const nonCurator = fictionalBlockedReview();
    expect(primaryAction([], nonCurator, loaded, 0)).toBeNull();
  });
  it("offers a covering curator every decision and the merge on an open change set", () => {
    expect(offeredActions(fictionalReview())).toEqual(["request_changes", "approve", "merge", "scrap"]);
  });

  // Spec: SOT-02 slice 1, the orchestrator's rule of 1 Nov: four eyes limits what an approval counts for, not who decides.
  it("offers an author-curator every decision on their own tool, the merge waiting for another curator", () => {
    const tool = { kind: "tool", itemId: "tool" } as const;
    const review = fictionalReview({
      summary: { coverage: [], uncovered: [tool], callerCurates: [tool], callerCovered: [] },
      actions: servedActions({ merge: "approvals_missing" }),
    });
    expect(offeredActions(review)).toEqual(["request_changes", "approve", "merge", "scrap"]);
    expect(actionAvailable("merge", review, loaded)).toBe(false);
    expect(curatesNone(review)).toBe(false);
  });

  it("offers nothing to a caller who curates none of the changed items, and says so", () => {
    const review = fictionalReview({ actions: servedActions({ approve: "curates_none", request_changes: "curates_none", scrap: "curates_none", merge: "curates_none" }) });
    expect(offeredActions(review)).toEqual([]);
    expect(curatesNone(review)).toBe(true);
    expect(curatesNone(fictionalReview())).toBe(false);
  });

  // Spec: F-A (Johannes, 25 Nov), an author merges their own routine work without curating it.
  it("offers an author who curates none the merge of their own routine work, without saying they cannot decide", () => {
    const review = fictionalReview({ actions: servedActions({ approve: "curates_none", request_changes: "curates_none", scrap: "curates_none" }) });
    expect(offeredActions(review)).toEqual(["merge"]);
    expect(curatesNone(review)).toBe(false);
  });

  it("when sent back, offers resubmit to whoever may propose and scrap to the curator, and hides what waits", () => {
    expect(offeredActions(sentBack(true))).toEqual(["resubmit", "scrap"]);
    expect(offeredActions(sentBack(false))).toEqual(["scrap"]);
    expect(actionReady("scrap", sentBack(true), loaded, typed("Out of scope"))).toBe(true);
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

    const waiting = fictionalReview({ actions: servedActions({ merge: "approvals_missing" }) });
    expect(actionAvailable("merge", waiting, acknowledged)).toBe(false);
    expect(actionAvailable("merge", fictionalReview({ head: "h2" }), acknowledged)).toBe(false);
  });

  it("weights merge once possible, else approve, and resubmit when sent back", () => {
    const review = fictionalReview();
    expect(primaryAction(offeredActions(review), review, loaded, 0)).toBe("merge");
    const waiting = fictionalReview({ actions: servedActions({ merge: "approvals_missing" }) });
    expect(primaryAction(offeredActions(waiting), waiting, loaded, 0)).toBe("approve");
    expect(primaryAction(offeredActions(sentBack(true)), sentBack(true), loaded, 0)).toBe("resubmit");
  });
});
