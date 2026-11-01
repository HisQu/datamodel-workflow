import { describe, expect, it } from "vitest";
import type { ListedGroup, SystemGroup } from "../../../api/access/accessModel";
import { moveAbove, moveTargets } from "./groupOrder";

/** Fictional groups of the installation's list, first on top. */
function group(groupId: string, options: { parentId?: string; system?: SystemGroup; manageable?: boolean } = {}): ListedGroup {
  return {
    groupId,
    name: groupId,
    parentId: options.parentId ?? null,
    projectId: null,
    system: options.system ?? null,
    grants: [],
    overrides: [],
    effective: [],
    fixed: [],
    memberIds: [],
    peopleIds: [],
    manageable: options.manageable ?? true,
  };
}

const LIST = [
  group("administrators", { system: "administrators" }),
  group("historians"),
  group("students", { parentId: "historians" }),
  group("editors"),
  group("readers"),
  group("everyone", { system: "everyone" }),
];

// Spec: accounts.md GS-3 and redesign R3-2 "The order": Administrators stay on top and Everyone
// last; a child group sits right below its parent and moves with it.
describe("moving a group in its list", () => {
  it("puts a group with the groups inside it directly above another", () => {
    expect(moveAbove(LIST, "historians", "readers")).toEqual(["administrators", "editors", "historians", "students", "readers", "everyone"]);
  });

  it("never moves a pinned group, nor puts a group above Administrators", () => {
    expect(moveAbove(LIST, "everyone", "editors")).toBeNull();
    expect(moveAbove(LIST, "editors", "administrators")).toBeNull();
    expect(moveTargets(LIST, "editors").map((target) => target.groupId)).toEqual(["historians"]);
  });

  it("keeps a group inside another among its siblings", () => {
    expect(moveAbove(LIST, "students", "editors")).toBeNull();
    expect(moveTargets(LIST, "students")).toEqual([]);
  });

  it("moves only groups the viewer manages, and only among them", () => {
    const list = LIST.map((listed) => (listed.groupId === "historians" || listed.groupId === "students" ? { ...listed, manageable: false } : listed));
    expect(moveAbove(list, "historians", "readers")).toBeNull();
    expect(moveAbove(list, "readers", "historians")).toBeNull();
    expect(moveAbove(list, "readers", "editors")).toEqual(["administrators", "historians", "students", "readers", "editors", "everyone"]);
  });
});
