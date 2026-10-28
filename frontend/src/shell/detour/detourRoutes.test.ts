import { describe, expect, it } from "vitest";
import { asDetour, backTargetOf, historyIndexOf, isDetourOfMatches, type WorkPlace } from "./detourRoutes";

const thread: WorkPlace["to"] = { pathname: "/threads/t-1", search: "?split=%2Fsources", hash: "" };

describe("back from a detour returns to where the work was left (F87)", () => {
  it("steps back through the history to the very entry of the work, past every page of the detour", () => {
    // Thread (entry 4) › Profile (5) › Connectors (6): Back goes two steps, to entry 4.
    expect(backTargetOf({ to: thread, historyIndex: 4 }, 6)).toEqual({ steps: -2 });
  });

  it("goes to the work's address when its entry isn't behind this one, and has no target without work", () => {
    expect(backTargetOf({ to: thread, historyIndex: null }, 6)).toEqual({ to: thread });
    expect(backTargetOf({ to: thread, historyIndex: 7 }, 6)).toEqual({ to: thread });
    expect(backTargetOf(null, 6)).toBeNull();
  });

  it("knows a detour from its route, a layout route covering every page under it", () => {
    expect(isDetourOfMatches([{ handle: asDetour({}) }, { handle: { help: "connectors" } }])).toBe(true);
    expect(isDetourOfMatches([{ handle: undefined }, { handle: { help: "threads" } }])).toBe(false);
    expect(historyIndexOf({ usr: null, key: "k", idx: 3 })).toBe(3);
    expect(historyIndexOf(null)).toBeNull();
  });
});
