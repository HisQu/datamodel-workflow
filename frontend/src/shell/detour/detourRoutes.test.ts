import { describe, expect, it } from "vitest";
import { asDetour, isDetourOfMatches } from "./detourRoutes";

describe("detour pages (F87)", () => {
  it("are known by their route, a layout route covering every page under it", () => {
    expect(isDetourOfMatches([{ handle: asDetour({}) }, { handle: { help: "connectors" } }])).toBe(true);
    expect(isDetourOfMatches([{ handle: undefined }, { handle: { help: "threads" } }])).toBe(false);
  });
});
