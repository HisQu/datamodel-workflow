import { describe, expect, it } from "vitest";
import type { ItemLocation } from "../../../api/content/reviewDecoders";
import { callerPart, unmarkedBecause } from "./callerPart";
import { fictionalReview } from "./reviewFixtures";

const tool: ItemLocation = { kind: "tool", itemId: "tool-1" };
const model: ItemLocation = { kind: "ontology_module", itemId: "core" };
const summary = (part: { callerCurates?: ItemLocation[]; callerOwnWork?: ItemLocation[] }) => ({
  coverage: [],
  uncovered: [],
  callerCovered: [],
  callerCurates: part.callerCurates ?? [],
  callerOwnWork: part.callerOwnWork ?? [],
});

// Spec: the follow-up of 14 Dec to the owner's decision ("we do not want the extra approve step"): who decides an item
// is module B's answer, the one its merge reads, so the panel beside a change and the section's bar never disagree.
describe("who decides an item, as the caller reads it", () => {
  it("is the caller's own change where the merge counts it as their own work", () => {
    const review = fictionalReview({ summary: summary({ callerOwnWork: [tool] }) });
    expect(callerPart(review, tool.itemId)).toBe("own_change");
    expect(unmarkedBecause(review, [tool.itemId])).toBe("own_change");
  });

  it("is curated by the caller where they curate it, and someone else's where neither holds", () => {
    const review = fictionalReview({ summary: summary({ callerCurates: [model] }) });
    expect(callerPart(review, model.itemId)).toBe("curates");
    expect(callerPart(review, tool.itemId)).toBe("others");
    expect(unmarkedBecause(review, [tool.itemId])).toBe("not_curator");
  });

  it("says nothing about marks on a change set already decided", () => {
    const merged = fictionalReview({ summary: summary({ callerOwnWork: [tool] }) });
    const decided = { ...merged, changeSet: { ...merged.changeSet, state: "merged" as const } };
    expect(unmarkedBecause(decided, [tool.itemId])).toBeNull();
  });
});
