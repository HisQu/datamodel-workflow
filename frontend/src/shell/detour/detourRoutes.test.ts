import { describe, expect, it } from "vitest";
import { asDetour, detourOfMatches, detourReturnOfMatches } from "./detourRoutes";

describe("detour pages (F87)", () => {
  it("are known by their route, a layout route covering every page under it", () => {
    expect(detourOfMatches([{ handle: asDetour({}) }, { handle: { help: "connectors" } }])).toEqual({ detour: true });
    expect(detourOfMatches([{ handle: undefined }, { handle: { help: "threads" } }])).toBeNull();
  });

  it("name it from the route's own params where the place depends on them (W-11c)", () => {
    const vita = asDetour({}, ({ batchId = "" }) => `/batches/${batchId}`);
    expect(
      detourReturnOfMatches([{ handle: vita, params: { batchId: "fictional-batch", vita: "fictional-vita" } }]),
    ).toBe("/batches/fictional-batch");
    // name where Back goes when the work isn't known, the deepest route deciding.
    expect(
      detourReturnOfMatches([{ handle: asDetour({}) }, { handle: asDetour({ help: "profile" }, "/profile") }]),
    ).toBe("/profile");
    expect(detourReturnOfMatches([{ handle: asDetour({}) }])).toBeNull();
  });
});
