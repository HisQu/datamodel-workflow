import { describe, expect, it } from "vitest";
import type { CuratorAssignment } from "../../../api/curatorsApi";
import { CURATABLE_ITEM_KINDS } from "../itemKindNames";
import { curationChanges, curationSummary } from "./curationSummary";

const kindWide = (userId: string, itemKind: string): CuratorAssignment => ({ assignmentId: `${userId}-${itemKind}`, userId, itemKind, itemId: null });

describe("curationSummary", () => {
  it("says a creator curates every kind", () => {
    const summary = curationSummary(CURATABLE_ITEM_KINDS.map((kind) => kindWide("cora", kind)), "cora");
    expect(summary.everyKind).toBe(true);
    expect(summary.kindWide).toHaveLength(CURATABLE_ITEM_KINDS.length);
  });

  it("lists one member's kinds in a fixed order and counts single items apart", () => {
    const assignments = [
      kindWide("ben", "tool"),
      kindWide("ben", "ontology_module"),
      kindWide("cora", "shapes"),
      { assignmentId: "one", userId: "ben", itemKind: "step", itemId: "a-step" },
    ];
    expect(curationSummary(assignments, "ben")).toEqual({ kindWide: ["ontology_module", "tool"], everyKind: false, singleItems: 1 });
  });
});

describe("curationChanges", () => {
  it("adds the newly chosen kinds and removes the dropped ones, leaving single items alone", () => {
    const assignments = [
      kindWide("ben", "tool"),
      kindWide("ben", "shapes"),
      { assignmentId: "one", userId: "ben", itemKind: "step", itemId: "a-step" },
    ];
    const changes = curationChanges(assignments, "ben", new Set(["tool", "prompt"]));
    expect(changes.add).toEqual(["prompt"]);
    expect(changes.remove.map((assignment) => assignment.itemKind)).toEqual(["shapes"]);
  });
});
