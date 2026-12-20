import { describe, expect, it } from "vitest";
import { rowProblems } from "./rowLayout.ts";

// Spec: the walk's "whole" check (orchestrator, 30 Nov 16:01): a tab strip shows no tab cut part-way, and its + and x
// start right after the last tab in view and stay inside the window.
describe("a row read as a browser's tab strip", () => {
  const view = { left: 0, right: 400 };
  const tabs = [
    { left: 0, right: 100 },
    { left: 104, right: 204 },
    { left: 208, right: 308 },
  ];
  const row = (changes = {}) => ({ view, items: tabs, next: { left: 312, right: 372 }, windowWidth: 1440, ...changes });

  it("accepts whole tabs with the buttons right after the last", () => {
    expect(rowProblems(row(), 24)).toEqual([]);
  });

  it("accepts tabs scrolled wholly out of view, as the hidden ones under N are", () => {
    expect(rowProblems(row({ items: [{ left: -104, right: -4 }, ...tabs] }), 24)).toEqual([]);
  });

  it("names a tab the view cuts", () => {
    expect(rowProblems(row({ view: { left: 0, right: 250 }, next: { left: 254, right: 314 } }), 24)).toEqual([
      "item 3 is cut by its view (208.0–308.0 in 0.0–250.0)",
      "what follows starts 50.0 px after the last item in view, not within 24",
    ]);
  });

  it("names buttons pinned far from the last tab, as the strip had them", () => {
    expect(rowProblems(row({ next: { left: 1300, right: 1360 } }), 24)).toEqual([
      "what follows starts 992.0 px after the last item in view, not within 24",
    ]);
  });

  it("names buttons that leave the window", () => {
    expect(rowProblems(row({ windowWidth: 360 }), 24)).toEqual([
      "what follows ends at 372.0 px, outside the window's 360",
    ]);
  });

  it("names a row with nothing in view or nothing after it", () => {
    expect(rowProblems(row({ items: [] }), 24)).toEqual(["no item is wholly in view"]);
    expect(rowProblems(row({ next: null }), 24)).toEqual(["nothing follows the items"]);
  });
});
