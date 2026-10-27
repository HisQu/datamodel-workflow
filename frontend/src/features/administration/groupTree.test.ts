import { describe, expect, it } from "vitest";
import type { Group } from "../../api/groupsApi";
import { groupTree, insideOf } from "./groupTree";

const group = (groupId: string, name: string, parentId: string | null = null): Group => ({ groupId, name, projectId: null, parentId });
const GROUPS = [group("j", "Junior editors", "e"), group("s", "Staff"), group("e", "Editors", "s"), group("a", "Archivists")];

describe("the installation's groups as a tree (F18)", () => {
  it("lists each group before the groups inside it, by name", () => {
    expect(groupTree(GROUPS).map((entry) => [entry.group.name, entry.depth])).toEqual([
      ["Archivists", 0],
      ["Staff", 0],
      ["Editors", 1],
      ["Junior editors", 2],
    ]);
  });

  it("keeps a group out of itself and the groups inside it", () => {
    expect([...insideOf("s", GROUPS)].sort()).toEqual(["e", "j", "s"]);
  });
});
