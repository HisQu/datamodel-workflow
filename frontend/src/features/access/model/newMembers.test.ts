import { describe, expect, it } from "vitest";
import type { ListedGroup, SystemGroup } from "../../../api/access/accessModel";
import { defaultGroupForNewMembers } from "./newMembers";

/** A fictional project group, as its list serves it; the list runs from the most powerful down. */
function group(groupId: string, system: SystemGroup | null = null): ListedGroup {
  return {
    groupId, name: groupId, parentId: null, projectId: "fictional-project", system,
    grants: [], overrides: [], effective: [], fixed: [], memberIds: [], peopleIds: [],
    manageable: true, membersManageable: true, removableMemberIds: [],
  };
}

const ADMINISTRATORS = group("administrators", "project_administrators");
const CURATORS = group("curators", "curators");
const CONTRIBUTORS = group("contributors", "contributors");
const SEMINAR = group("seminar");
const READERS = group("readers", "readers");

// Spec: IM-PROJECTS Permissions, "a default group for new users, invitations that carry a preset
// role" (F133); accounts.md GS-5, "Default group when adding people". A person added or let in
// without a choice never lands in the most powerful group by default.
describe("the group new members join unless someone chooses another", () => {
  it("is the project's default group for new members, Contributors, wherever it is offered", () => {
    expect(defaultGroupForNewMembers([ADMINISTRATORS, CURATORS, CONTRIBUTORS, READERS])).toBe(CONTRIBUTORS);
  });

  it("is the least powerful group offered when Contributors is not, never the top one", () => {
    expect(defaultGroupForNewMembers([ADMINISTRATORS, CURATORS, SEMINAR, READERS])).toBe(READERS);
    expect(defaultGroupForNewMembers([ADMINISTRATORS, CURATORS])).toBe(CURATORS);
    expect(defaultGroupForNewMembers([])).toBeUndefined();
  });
});
