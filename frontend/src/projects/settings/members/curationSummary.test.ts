import { describe, expect, it } from "vitest";
import type { CuratorAssignment } from "../../../api/curatorsApi";
import { curationChanges, curationSummary, ownKindWide } from "./curationSummary";

/** As the server lists them: the curatable kinds come from its settings response. */
const KINDS = ["artifact", "corpus", "knowledge_data", "ontology_module", "step", "tool"];

const kindWide = (userId: string, itemKind: string): CuratorAssignment => ({ assignmentId: `${userId}-${itemKind}`, userId, itemKind, itemId: null });

describe("curationSummary", () => {
  it("says a creator curates every kind", () => {
    const summary = curationSummary([...KINDS].reverse(), 0, KINDS);
    expect(summary.everyKind).toBe(true);
    expect(summary.kindWide).toEqual(KINDS);
  });

  it("lists the kinds in the server's order, unknown ones last, and counts single items apart", () => {
    expect(curationSummary(["tool", "shapes", "ontology_module"], 1, KINDS)).toEqual({ kindWide: ["ontology_module", "tool", "shapes"], everyKind: false, singleItems: 1 });
  });
});

describe("ownKindWide", () => {
  it("takes one member's kind-wide assignments, not single items or other members'", () => {
    const assignments = [kindWide("ben", "tool"), kindWide("cora", "shapes"), { assignmentId: "one", userId: "ben", itemKind: "step", itemId: "a-step" }];
    expect(ownKindWide(assignments, "ben")).toEqual(["tool"]);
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
