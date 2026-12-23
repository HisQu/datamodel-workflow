import { describe, expect, it } from "vitest";
import type { ListedGroup, ListedPerson, SystemGroup } from "../../../api/access/accessModel";
import { moveAbove, moveTargets, restoredPosition, viaGroups } from "./groupOrder";

/** Fictional groups of the installation's list, first on top. */
function group(
  groupId: string,
  options: { parentId?: string; system?: SystemGroup; manageable?: boolean } = {},
): ListedGroup {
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
    membersManageable: options.manageable ?? true,
    removableMemberIds: [],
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
    expect(moveAbove(LIST, "historians", "readers")).toEqual([
      "administrators",
      "editors",
      "historians",
      "students",
      "readers",
      "everyone",
    ]);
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

  // Spec: undoing an exclusion puts the group back where it stood, since the place decides who
  // manages whom (Sol round 4, R4).
  it("puts a group included again back above the group that followed it", () => {
    const former = ["administrators", "historians", "editors", "readers"];
    expect(restoredPosition(["administrators", "editors", "readers", "historians"], "historians", former)).toEqual(
      former,
    );
    expect(restoredPosition(["administrators", "readers", "historians"], "historians", former)).toEqual([
      "administrators",
      "historians",
      "readers",
    ]);
    expect(restoredPosition(["administrators", "historians"], "historians", ["administrators", "historians"])).toEqual([
      "administrators",
      "historians",
    ]);
  });

  it("moves only groups the viewer manages, and only among them", () => {
    const list = LIST.map((listed) =>
      listed.groupId === "historians" || listed.groupId === "students" ? { ...listed, manageable: false } : listed,
    );
    expect(moveAbove(list, "historians", "readers")).toBeNull();
    expect(moveAbove(list, "readers", "historians")).toBeNull();
    expect(moveAbove(list, "readers", "editors")).toEqual([
      "administrators",
      "historians",
      "students",
      "readers",
      "editors",
      "everyone",
    ]);
  });
});

// Spec: GR-2 and Sol critique C11: a group reaches the people of the groups inside it, and the
// lists say through which, as the server's `paths` give them (efcad949b).
describe("whom a group reaches through a group inside it", () => {
  const person = (userId: string, paths: readonly (readonly string[])[]): ListedPerson => ({
    userId,
    groupIds: ["historians"],
    itemCurations: [],
    paths,
  });
  const people = [person("fictional-hanna", [["historians", "students", "first-years"]]), person("fictional-ada", [])];

  it("names the groups below the listed one down to the person's own, and nothing for its own member", () => {
    expect(viaGroups(people, "fictional-hanna", "historians")).toEqual(["students", "first-years"]);
    expect(viaGroups(people, "fictional-ada", "historians")).toBeNull();
    expect(viaGroups(people, "fictional-nobody", "historians")).toBeNull();
  });
});
