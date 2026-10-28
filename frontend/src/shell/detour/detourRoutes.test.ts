import { describe, expect, it } from "vitest";
import { asDetour, detourOfMatches } from "./detourRoutes";

describe("detour pages (F87)", () => {
  it("are known by their route, a layout route covering every page under it", () => {
    expect(detourOfMatches([{ handle: asDetour({}) }, { handle: { help: "connectors" } }])).toEqual({ detour: true });
    expect(detourOfMatches([{ handle: undefined }, { handle: { help: "threads" } }])).toBeNull();
  });

  it("name where Back goes when the work isn't known, the deepest route deciding", () => {
    expect(detourOfMatches([{ handle: asDetour({}) }, { handle: asDetour({ help: "profile" }, "/profile") }])?.returnTo).toBe("/profile");
  });
});
