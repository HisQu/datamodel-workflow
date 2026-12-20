import { describe, expect, it } from "vitest";
import { panelBounds } from "./crop.ts";

// Spec: accepted R5 crop contract: one visible panel wholly within the viewport.
describe("literal sandbox panel bounds", () => {
  const rectangle = { x: 20, y: 30, width: 100, height: 50 };
  // Only the browser boundary is fictional: filtering represents a hidden duplicate.
  function pageFor(bounds = rectangle, visible = 1) {
    return {
      viewportSize: () => ({ width: 800, height: 600 }),
      locator: () => ({
        filter: ({ visible: onlyVisible }) => ({
          count: async () => (onlyVisible ? visible : visible + 1),
          boundingBox: async () => bounds,
        }),
      }),
    };
  }
  it("returns the browser's measured rectangle despite a hidden duplicate", async () => {
    expect(await panelBounds(pageFor(), ".panel")).toEqual({ x: 20, y: 30, width: 100, height: 50 });
  });
  it.each([0, 2])("refuses %i visible matches", async (count) => {
    await expect(panelBounds(pageFor(rectangle, count), ".panel")).rejects.toThrow(/exactly one visible/);
  });
  it.each([
    null,
    { ...rectangle, x: -1 },
    { ...rectangle, x: 790 },
    { ...rectangle, y: 590 },
    { ...rectangle, width: 0 },
    { ...rectangle, height: -1 },
    { ...rectangle, x: NaN },
    { ...rectangle, width: Infinity },
  ])("refuses a missing, partial or invalid rectangle: %j", async (bounds) => {
    await expect(panelBounds(pageFor(bounds), ".panel")).rejects.toThrow(/fit within the viewport/);
  });
});
