import { describe, expect, it } from "vitest";
import type { ListedGroup, SystemGroup } from "../../../api/access/accessModel";
import { defaultGroupForNewMembers, newMemberGroupId } from "./newMembers";

/** A fictional project group, as its list serves it; the list runs from the most powerful down. */
function group(groupId: string, system: SystemGroup | null = null): ListedGroup {
  return {
    groupId,
    name: groupId,
    parentId: null,
    projectId: "fictional-project",
    system,
    grants: [],
    overrides: [],
    effective: [],
    fixed: [],
    memberIds: [],
    peopleIds: [],
    manageable: true,
    membersManageable: true,
    removableMemberIds: [],
  };
}

const ADMINISTRATORS = group("administrators", "project_administrators");
const CURATORS = group("curators", "curators");
const CONTRIBUTORS = group("contributors", "contributors");
const SEMINAR = group("seminar");
const READERS = group("readers", "readers");
const GROUPS = [ADMINISTRATORS, CURATORS, CONTRIBUTORS, SEMINAR, READERS];

// Spec: Johannes, 17 Nov 09:07: the group a new join link presets "should be comfigurable by the
// project … join links being reader by default makese sense b4 any adjustments, but you create
// them from within a group most of the times"; F133: "a default group for new users".
describe("the group new members join", () => {
  // A chosen group removed since comes from the server as none (Sol, 18 Nov): the server's one
  // policy decides that, not this screen.
  it("is the project's Readers until the project chooses another", () => {
    expect(newMemberGroupId(GROUPS, null)).toBe("readers");
    expect(newMemberGroupId(GROUPS, "seminar")).toBe("seminar");
  });
});

// Spec: the same; accounts.md GS-5, "Default group when adding people". A person added or let in
// without a choice never lands in the most powerful group by default.
describe("the group a new link or Add people starts at", () => {
  it("is the least powerful group offered where the maker may not give the one asked for, never the top one", () => {
    expect(defaultGroupForNewMembers([ADMINISTRATORS, CURATORS, SEMINAR], "readers")).toBe(SEMINAR);
    expect(defaultGroupForNewMembers([ADMINISTRATORS, CURATORS], undefined)).toBe(CURATORS);
    expect(defaultGroupForNewMembers([], "readers")).toBeUndefined();
    // is the group asked for (the project's setting, or the group a link is made from) wherever it is offered.
    expect(defaultGroupForNewMembers(GROUPS, "readers")).toBe(READERS);
    expect(defaultGroupForNewMembers(GROUPS, "seminar")).toBe(SEMINAR);
  });
});
