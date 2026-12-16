import { describe, expect, it } from "vitest";
import type { ContradictingItem } from "../../../api/content/mergeBlockDecoders";
import type { ModuleUpdate } from "../../../api/content/reviewDecoders";
import { fictionalBlockedReview } from "../state/reviewFixtures";
import { retiringImport } from "./retiringImport";

const update: ModuleUpdate = {
  module: "core", name: "Fictional core", itemVersion: null, repository: "https://example.org/fictional/model.git", oldRef: "main", ref: "main",
  oldCommit: "a".repeat(40), newCommit: "b".repeat(40), oldRelease: "1.0.0", newRelease: "2.0.0", oldLicence: null, licence: null,
};
const item = (itemId: string, name: string, retiredByAnImport: boolean): ContradictingItem => ({
  item: { kind: retiredByAnImport ? "few_shot_example" : "label_list", itemId, name, reference: `${itemId}@1` }, contradictions: 2, retiredByAnImport,
});

function review(moduleUpdates: readonly ModuleUpdate[], contradictingItems: readonly ContradictingItem[]) {
  const blocked = fictionalBlockedReview();
  return { ...blocked, moduleUpdates, mergeBlocks: { ...blocked.mergeBlocks, contradictingItems } };
}

// Spec: reviews.md R-3 (16 Dec): an upstream import an inconsistency blocks is prepared again for the same repository and
// the branch its pins follow, with the contradicting items an import may retire in its input `retire`, one per line.
describe("the import that retires what contradicts it", () => {
  it("names the same version and only the items an import may retire", () => {
    expect(retiringImport(review([update], [item("ex-1", "Gerold", true), item("list-1", "Places", false), item("ex-2", "Adelheid", true)]))).toEqual({
      inputs: { version: "https://example.org/fictional/model.git main", retire: "ex-1\nex-2" },
      names: ["Gerold", "Adelheid"],
    });
  });

  it("names the imported commit where the pins follow no branch", () => {
    expect(retiringImport(review([{ ...update, ref: null }], [item("ex-1", "Gerold", true)]))?.inputs["version"]).toBe(`https://example.org/fictional/model.git ${"b".repeat(40)}`);
  });

  it("offers nothing for a change that imports nothing, or where no item may be retired", () => {
    expect(retiringImport(review([], [item("ex-1", "Gerold", true)]))).toBeNull();
    expect(retiringImport(review([update], [item("list-1", "Places", false)]))).toBeNull();
  });
});
