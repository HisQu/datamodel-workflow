import { expect, it } from "vitest";
import { targetCopyDestination } from "./useCopyDestination";

// Spec: review of E3 round 2 (P3) and IM-PROJECTS (24 Nov): a save is titled a copy only where it makes one, as
// `itemEditAt` saves it: an item the project doesn't hold, such as the library's, or one the person chose to derive.
// An ordinary edit of the project's own Workflow is its next version, and a new Workflow is no copy.
const derivation = { itemId: "copy-1", within: null, chosen: false } as const;

it("titles a copy only where the save makes one", () => {
  expect(
    targetCopyDestination({ itemId: "own-1", base: "own-1@a", derivation }, "Letters of Sonstwo", null),
  ).toBeNull();
  expect(
    targetCopyDestination({ itemId: "lib-1", base: "lib-1@a", derivation }, "Letters of Sonstwo", "Letters of Sonstwo"),
  ).toBe("Letters of Sonstwo");
  expect(
    targetCopyDestination(
      { itemId: "own-1", base: "own-1@a", derivation: { ...derivation, chosen: true } },
      "Letters of Sonstwo",
      null,
    ),
  ).toBe("Letters of Sonstwo");
  expect(targetCopyDestination({ itemId: "new-1", base: null }, "Letters of Sonstwo", null)).toBeNull();
});
