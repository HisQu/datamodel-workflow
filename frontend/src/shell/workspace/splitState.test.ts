import { describe, expect, it } from "vitest";
import { initialSplitState, nextSplitState, type SplitEvent, type SplitState } from "./splitState";

const run = (state: SplitState, ...events: SplitEvent[]) => events.reduce(nextSplitState, state);

describe("the split view's state (WA-10)", () => {
  it("opens the second pane from the address, and a reload keeps it", () => {
    const reloaded = initialSplitState("/threads/t1#4");
    expect(reloaded.side).toBe("/threads/t1#4");
    expect(reloaded.frame).toEqual({ key: 0, source: "/threads/t1#4", running: false });
  });

  it("keeps the second pane when a link in the main pane drops `split`", () => {
    const open = run(initialSplitState(null), { type: "addressRead", side: "/documents", closing: false });
    const afterLink = run(open, { type: "addressRead", side: null, closing: false });
    expect(afterLink.side).toBe("/documents");
    expect(afterLink.frame).toBe(open.frame);
  });

  it("never reloads the frame for a path it reported itself", () => {
    const open = run(initialSplitState("/documents"), { type: "frameReported", path: "/documents" });
    const moved = run(open, { type: "frameReported", path: "/documents/d1@v1" }, { type: "addressRead", side: "/documents/d1@v1", closing: false });
    expect(moved.side).toBe("/documents/d1@v1");
    expect(moved.frame).toEqual({ key: 0, source: "/documents", running: true });
  });

  it("loads the frame afresh for a new `split`: Back, a pasted link, swap", () => {
    const open = run(initialSplitState("/documents"), { type: "frameReported", path: "/documents" });
    const swapped = run(open, { type: "addressRead", side: "/threads/t1", closing: false });
    expect(swapped.frame).toEqual({ key: 1, source: "/threads/t1", running: false });
  });

  // Spec: WA-10, F53: only the owner's closing navigation closes the split; a stopped one changes nothing.
  it("closes only when the owner's closing navigation arrives, and then for good", () => {
    const open = run(initialSplitState("/documents"), { type: "activated", pane: "side" }, { type: "frameReported", path: "/documents" });
    const closed = run(open, { type: "addressRead", side: null, closing: true });
    expect(closed).toMatchObject({ side: null, addressSide: null, frame: null, active: "main" });
    expect(run(closed, { type: "frameReported", path: "/documents" }).side).toBeNull();
    expect(run(closed, { type: "activated", pane: "side" }).active).toBe("main");
  });

  it("makes the side pane active only while it is open", () => {
    expect(run(initialSplitState(null), { type: "activated", pane: "side" }).active).toBe("main");
    expect(run(initialSplitState("/documents"), { type: "activated", pane: "side" }).active).toBe("side");
  });
});
