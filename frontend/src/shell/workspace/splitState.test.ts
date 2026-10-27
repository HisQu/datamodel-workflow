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
    const open = run(initialSplitState(null), { type: "addressRead", side: "/documents" });
    const afterLink = run(open, { type: "addressRead", side: null });
    expect(afterLink.side).toBe("/documents");
    expect(afterLink.frame).toBe(open.frame);
  });

  it("never reloads the frame for a path it reported itself", () => {
    const open = run(initialSplitState("/documents"), { type: "frameReported", path: "/documents" });
    const moved = run(open, { type: "frameReported", path: "/documents/d1@v1" }, { type: "addressRead", side: "/documents/d1@v1" });
    expect(moved.side).toBe("/documents/d1@v1");
    expect(moved.frame).toEqual({ key: 0, source: "/documents", running: true });
  });

  it("loads the frame afresh for a new `split`: Back, a pasted link, swap", () => {
    const open = run(initialSplitState("/documents"), { type: "frameReported", path: "/documents" });
    const swapped = run(open, { type: "addressRead", side: "/threads/t1" });
    expect(swapped.frame).toEqual({ key: 1, source: "/threads/t1", running: false });
  });

  it("closes only on `closed`, and the old address can't reopen it", () => {
    const open = run(initialSplitState("/documents"), { type: "activated", pane: "side" });
    const closed = run(open, { type: "closed" });
    expect(closed).toMatchObject({ side: null, frame: null, active: "main" });
    // The render before the address drops `split` still has the old one: nothing changes.
    expect(closed.addressSide).toBe("/documents");
    expect(run(closed, { type: "addressRead", side: null }).side).toBeNull();
    expect(run(closed, { type: "frameReported", path: "/documents" }).side).toBeNull();
  });

  it("makes the side pane active only while it is open", () => {
    expect(run(initialSplitState(null), { type: "activated", pane: "side" }).active).toBe("main");
    expect(run(initialSplitState("/documents"), { type: "activated", pane: "side" }).active).toBe("side");
  });
});
