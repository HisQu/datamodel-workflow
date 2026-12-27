// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readAccessList, readPersonPanel } from "../../../api/access/accessApi";
import { refused } from "../../../api/access/decisionFixtures";
import {
  CORE,
  world,
  startWorld,
  endWorld,
  open,
  dialog,
  fields,
  optionsOf,
  choose,
  button,
  press,
  pageText,
} from "./addToProjectTestFixture";

// Spec: F127, "adding people to a project and giving them roles, findable by an administrator"; the
// behaviour of Project › Access › Add people for an existing account (accounts.md GS-3 to GS-5).
// The server decides on the project, the groups and the addition; what it would refuse is said
// before it can be asked. The dialog stands on the window's real project provider.

vi.mock("../../../api/access/accessApi", async (original) => ({
  ...(await original()),
  readAccessList: vi.fn(),
  readPersonPanel: vi.fn(),
}));
vi.mock("../../../api/settingsApi", async (original) => ({ ...(await original()), readProjectSettings: vi.fn() }));
vi.mock("../../../api/projectsApi", async (original) => ({
  ...(await original()),
  listProjects: vi.fn(),
  readProject: vi.fn(),
}));
vi.mock("../../../api/groupsApi", async (original) => ({ ...(await original()), listGivers: vi.fn() }));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: {} }) }));
vi.mock("../../../session/sessionMachine", () => ({ sessionDecision: vi.fn() }));
beforeEach(startWorld);
afterEach(endWorld);

describe("AddToProject", () => {
  it("puts someone in no group there into the new-member group, at once and with Undo", async () => {
    await open();
    expect(optionsOf(fields()[0])).toEqual(["Choose a project", "Fictional chronicle", "Fictional ledger", "DMW"]);
    expect(button("Add")?.disabled).toBe(true);
    await choose(fields()[0], "chronicle");
    // The project's own groups; an installation group is the control beside this one.
    expect(optionsOf(fields()[1])).toEqual(["Administrators", "Contributors", "Readers"]);
    expect(fields()[1]?.selectedOptions[0]?.textContent).toBe("Readers");
    await press("Add");

    expect(world.writes).toEqual(['POST /api/accounts/groups/readers/members {"user_id":"bruno"}']);
    expect(dialog()).toBeNull();
    expect(pageText()).toContain("Bruno Beispiel is in Readers (Fictional chronicle).");
    // The project's other pages in the window read again who may do what there, after each change.
    const revision = world.window?.decisionsRevision("chronicle") ?? 0;
    await press("Undo");
    expect(world.window?.decisionsRevision("chronicle")).toBe(revision + 1);
    expect(world.writes[1]).toBe("DELETE /api/accounts/groups/readers/members/bruno");
  });

  it("starts at the group the project's rule names, else at the least powerful one, saying why", async () => {
    world.newMemberGroup = "contributors";
    await open();
    await choose(fields()[0], "chronicle");
    expect(fields()[1]?.value).toBe("contributors");
    world.addable = ["readers"];
    await choose(fields()[0], "ledger");
    await choose(fields()[0], "chronicle");
    expect(fields()[1]?.value).toBe("readers");
    expect(dialog()?.textContent).toContain("You may not give Contributors, so this starts at Readers.");
  });

  it("starts at no group for someone who is in one there, and names it", async () => {
    world.isIn = ["readers"];
    world.addable = ["administrators", "contributors"];
    // Also where the project's newcomers start at a group this person could be given.
    world.newMemberGroup = "contributors";
    await open();
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).toContain("Bruno Beispiel is already in Readers here.");
    expect(optionsOf(fields()[1]).slice(1)).toEqual(["Administrators", "Contributors"]);
    expect(fields()[1]?.value).toBe("");
    expect(button("Add")?.disabled).toBe(true);
    await choose(fields()[1], "contributors");
    await press("Add");
    expect(world.writes).toEqual(['POST /api/accounts/groups/contributors/members {"user_id":"bruno"}']);
  });

  it.each([
    ["DMW's own project", CORE, "DMW's own project is read-only."],
    [
      "a project whose people the viewer may not manage",
      refused({ needs: "manage_people", holders: [], deciders: ["Rita Lesefeld"], canRequest: false }),
      "You need “Manage people and groups below your highest group”",
    ],
  ])("says why nobody is added to %s, and reads and names none of its groups", async (_, answer, why) => {
    world.decision = answer;
    await open();
    await choose(fields()[0], "dmw");
    expect(dialog()?.textContent).toContain(why);
    // In no form of the dialog's: a refusal may bring its own, to ask for access.
    expect(dialog()?.querySelector("form")).toBeNull();
    expect(fields()).toHaveLength(1);
    expect(button("Add")?.disabled).toBe(true);
    expect(readAccessList).not.toHaveBeenCalled();
    expect(readPersonPanel).not.toHaveBeenCalled();
  });

  it.each([
    [
      "is in every group",
      () => {
        world.isIn = ["administrators", "contributors", "readers"];
      },
      "Bruno Beispiel is in every group of this project already.",
    ],
    [
      "can't sign in any more",
      () => {
        world.signsIn = false;
      },
      "Bruno Beispiel can't sign in at the moment",
    ],
    [
      "could only be given what the viewer may not give",
      () => undefined,
      "There is no group here you may give.Rita Lesefeld can add people.",
    ],
  ])("says why there is no group for someone who %s", async (_, arrange, why) => {
    world.addable = [];
    arrange();
    await open();
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).toContain(why);
    expect(fields()).toHaveLength(1);
    expect(button("Add")?.disabled).toBe(true);
  });

  it("lists no project the window doesn't let the viewer open", async () => {
    world.administrator = false;
    await open();
    expect(optionsOf(fields()[0])).toEqual(["Choose a project", "Fictional chronicle", "Fictional ledger"]);
  });
});
