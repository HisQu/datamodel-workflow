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
    actions: servedActions({
      approve: STATE,
      request_changes: STATE,
      merge: STATE,
      resubmit: mayPropose ? null : "missing_permission",
    }),
  });
  return { ...review, changeSet: { ...review.changeSet, state: "sent_back" } };
}

describe("decision rules", () => {
  // Spec: Johannes, 4 Nov 19:22 ("he didn't get guided clearly") and 3 Dec 11:10 ("do i need to go through 62 manually"):
  // the action that settles module B's next step leads, and the web keeps no rule of its own beside it.
  it("leads with the action that settles module B's next step", () => {
    const at = (nextStep: Review["openDecisions"]["nextStep"]) => {
      const review = fictionalReview();
      return fictionalReview({
        openDecisions: { ...review.openDecisions, nextStep },
        ...(nextStep === "approvals" ? { actions: servedActions({ merge: "approvals_missing" }) } : {}),
      });
    };
    expect(primaryAction(offeredActions(at("blocked")), at("blocked"), loaded)).toBe("request_changes");
    expect(primaryAction(offeredActions(at("approvals")), at("approvals"), loaded)).toBe("approve");
    expect(primaryAction(offeredActions(at("confirm")), at("confirm"), loaded)).toBe("merge");
    // R-3: an unchecked version is checked first ("Check this version"), so no decision leads, least of all a send-back.
    expect(primaryAction(offeredActions(at("check")), at("check"), loaded)).toBeNull();
    // Uncovered items the viewer's own merge covers lead with merge, not with an approval (Sol r2, the image check of 3 Dec).
    const covered = at("merge");
    const ownMerge = {
      ...covered,
      summary: { ...covered.summary, uncovered: [{ kind: "ontology_module" as const, itemId: "core" }] },
    };
    expect(primaryAction(offeredActions(ownMerge), ownMerge, loaded)).toBe("merge");
    // weights merge once possible, else approve, and resubmit when sent back.
    {
      const review = fictionalReview();
      expect(primaryAction(offeredActions(review), review, loaded)).toBe("merge");
      const waiting = fictionalReview({ actions: servedActions({ merge: "approvals_missing" }) });
      expect(primaryAction(offeredActions(waiting), waiting, loaded)).toBe("approve");
      expect(primaryAction(offeredActions(sentBack(true)), sentBack(true), loaded)).toBe("resubmit");
    }
  });
  // Spec: 14 Dec (the owner's words: Approve appears only where the project's rule needs another person; an image
  // check of the trust package's walk: "Änderungssatz freigeben" and "Zurücksenden" beside Merge on Ada's own change).
  it("offers Approve only where the merge waits for an approval the caller's counts for, and no send-back to oneself", () => {
    const alone = fictionalReview();
    expect(offeredActions(alone, "u")).toEqual(["merge", "scrap"]);
    const waiting = fictionalReview({ actions: servedActions({ merge: "approvals_missing" }) });
    expect(offeredActions(waiting, "konrad")).toEqual(["request_changes", "approve", "merge", "scrap"]);
    const ownKept = { ...waiting, summary: { ...waiting.summary, callerCovered: [] } };
    expect(offeredActions(ownKept, "u")).not.toContain("approve");
    const fromRun = { ...alone, changeSet: { ...alone.changeSet, originThreadEntries: ["run#12"] } };
    expect(offeredActions(fromRun, "u")).toContain("request_changes");
  });
  // Spec: Johannes, 4 Nov 19:22 ("he didn't get guided clearly") and 3 Dec 11:10 ("do i need to go through 62 manually"):
  // the action that settles the next admission decision leads; unmarked units decide nothing, so the one confirmation
  // the open conflicts need is given in the merge form, and merge leads.
  it("leads with merge, which takes the one confirmation, however many units are unmarked", () => {
    const ready = fictionalReview();
    expect(ready.openFindings.needsAcknowledgement).toBe(true);
    expect(primaryAction(offeredActions(ready), ready, loaded)).toBe("merge");
    expect(actionAvailable("merge", ready, loaded)).toBe(true);
  });
  // Spec: reviews.md R-3: a blocked head cannot merge even acknowledged; send-back leads.
  it("leads with send-back and refuses a blocked merge despite acknowledgement", () => {
    const review = fictionalBlockedReview();
    expect(offeredActions(review)).toContain("merge");
    expect(actionAvailable("merge", review, loaded)).toBe(false);
    expect(actionReady("merge", review, acknowledged, typed("Merge", "Acknowledged"))).toBe(false);
    expect(primaryAction(offeredActions(review), review, loaded)).toBe("request_changes");
    expect(actionReady("request_changes", review, loaded, typed("Revise the shapes"))).toBe(true);
  });

  // Spec: R-3: the server owns the block, irrespective of displayed findings or their count.
  it("obeys the server's decision rather than inferring it from violations", () => {
    const blocks = fictionalBlockedReview().mergeBlocks;
    const review = fictionalReview({ mergeBlocks: { ...blocks, blocked: false } });
    expect(actionAvailable("merge", review, loaded)).toBe(true);
    expect(primaryAction(offeredActions(review), review, loaded)).toBe("merge");
    const nonCurator = fictionalBlockedReview();
    expect(primaryAction([], nonCurator, loaded)).toBeNull();
  });
  it("offers a covering curator who may merge alone the merge, a send-back and a scrap, and no approval", () => {
    expect(offeredActions(fictionalReview())).toEqual(["request_changes", "merge", "scrap"]);
  });

  // Spec: SOT-02 slice 1, the orchestrator's rule of 1 Nov: four eyes limits what an approval counts for, not who decides.
  it("offers an author-curator the decisions on their own tool, the merge waiting for another curator, and no approval that counts for nothing", () => {
    const tool = { kind: "tool", itemId: "tool" } as const;
    const review = fictionalReview({
      summary: { coverage: [], uncovered: [tool], callerCurates: [tool], callerCovered: [], callerOwnWork: [] },
      actions: servedActions({ merge: "approvals_missing" }),
    });
    expect(offeredActions(review)).toEqual(["request_changes", "merge", "scrap"]);
    expect(actionAvailable("merge", review, loaded)).toBe(false);
    expect(curatesNone(review)).toBe(false);
  });

  it("offers nothing to a caller who curates none of the changed items, and says so", () => {
    const review = fictionalReview({
      actions: servedActions({
        approve: "curates_none",
        request_changes: "curates_none",
        scrap: "curates_none",
        merge: "curates_none",
      }),
    });
    expect(offeredActions(review)).toEqual([]);
    expect(curatesNone(review)).toBe(true);
    expect(curatesNone(fictionalReview())).toBe(false);
  });

  // Spec: F-A (Johannes, 25 Nov), an author merges their own routine work without curating it.
  it("offers an author who curates none the merge of their own routine work, without saying they cannot decide", () => {
    const review = fictionalReview({
      actions: servedActions({ approve: "curates_none", request_changes: "curates_none", scrap: "curates_none" }),
    });
    expect(offeredActions(review)).toEqual(["merge"]);
    expect(curatesNone(review)).toBe(false);
  });

  it("when sent back, offers resubmit to whoever may propose and scrap to the curator, and hides what waits", () => {
    expect(offeredActions(sentBack(true))).toEqual(["resubmit", "scrap"]);
    expect(offeredActions(sentBack(false))).toEqual(["scrap"]);
    expect(actionReady("scrap", sentBack(true), loaded, typed("Out of scope"))).toBe(true);
  });

  it("needs a reason to request changes or to scrap; a merge's reason is optional (FR-VERSION-3, 14 Dec)", () => {
    const review = fictionalReview();
    expect(actionReady("request_changes", review, loaded, typed("  "))).toBe(false);
    expect(actionReady("request_changes", review, loaded, typed("Name the source"))).toBe(true);
    expect(actionReady("scrap", review, loaded, typed(""))).toBe(false);
    expect(actionReady("approve", review, loaded, typed(""))).toBe(true);
    // Left empty, the merge records that it merged as proposed (`DecisionForm`).
    expect(actionReady("merge", review, acknowledged, typed("  ", "Checked by hand"))).toBe(true);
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
});
