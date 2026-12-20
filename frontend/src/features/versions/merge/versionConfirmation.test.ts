import { describe, expect, it } from "vitest";
import type { SubjectPlan, VersionPlan } from "../../../api/content/versionDecoders";
import { chosenBump, confirmedBumps, NO_CHANGED_BUMPS, planRows, withChoice } from "./versionConfirmation";

const subject = (overrides: Partial<SubjectPlan>): SubjectPlan => ({
  itemId: null,
  current: "1.2.0",
  proposed: "1.3.0",
  bump: "minor",
  reasons: ["steps_added"],
  mayChangeMethod: false,
  removed: false,
  versionsByBump: { patch: "1.2.1", minor: "1.3.0", major: "2.0.0" },
  ...overrides,
});

const PLAN: VersionPlan = {
  changeSetId: "cs-1",
  head: "h1",
  whole: subject({}),
  items: [
    subject({
      itemId: "prompt",
      current: "2.0.1",
      proposed: "2.1.0",
      reasons: ["prompt_text_changed"],
      mayChangeMethod: true,
    }),
    subject({ itemId: "new-step", current: null, proposed: null, bump: null, reasons: [] }),
    subject({ itemId: "old-tool", proposed: null, bump: null, reasons: [], removed: true }),
  ],
};

describe("confirming version labels at merge (ADR-0033 D3)", () => {
  it("lists the project content first, then each item, with what DMW proposes", () => {
    const rows = planRows(PLAN);
    expect(rows.map((row) => [row.itemId, row.status, row.proposal])).toEqual([
      [null, "bump", "minor"],
      ["prompt", "bump", "minor"],
      ["new-step", "new", null],
      ["old-tool", "removed", null],
    ]);
  });

  it("prefills each choice with DMW's proposal and sends every proposal the person kept as confirmed", () => {
    expect(confirmedBumps(PLAN, NO_CHANGED_BUMPS)).toEqual({ versionBump: "minor", itemBumps: { prompt: "minor" } });
  });

  it("sends the person's changed bump, never one for a new or removed item", () => {
    const [whole, prompt, newStep] = planRows(PLAN);
    if (whole === undefined || prompt === undefined || newStep === undefined) throw new Error("rows missing");
    const choices = withChoice(withChoice(NO_CHANGED_BUMPS, prompt, "major"), whole, "patch");
    expect(chosenBump(prompt, choices)).toBe("major");
    expect(chosenBump(newStep, withChoice(choices, newStep, "major"))).toBeNull();
    expect(confirmedBumps(PLAN, withChoice(choices, newStep, "major"))).toEqual({
      versionBump: "patch",
      itemBumps: { prompt: "major" },
    });
  });

  it("drops a choice for an item the reloaded plan no longer changes", () => {
    const [, prompt] = planRows(PLAN);
    if (prompt === undefined) throw new Error("row missing");
    const choices = withChoice(NO_CHANGED_BUMPS, prompt, "major");
    const reloaded: VersionPlan = { ...PLAN, items: PLAN.items.filter((item) => item.itemId !== "prompt") };
    expect(confirmedBumps(reloaded, choices)).toEqual({ versionBump: "minor", itemBumps: {} });
  });

  it("starts the project content at 1.0.0 before its first label, sending no bump for it", () => {
    const first: VersionPlan = { ...PLAN, whole: subject({ current: null, proposed: null }), items: [] };
    expect(planRows(first)[0]?.status).toBe("new");
    expect(confirmedBumps(first, NO_CHANGED_BUMPS)).toEqual({ versionBump: null, itemBumps: {} });
  });
});
