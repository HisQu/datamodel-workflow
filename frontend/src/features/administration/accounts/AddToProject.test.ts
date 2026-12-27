// @vitest-environment happy-dom
import { act, createElement, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readAccessList, readPersonPanel } from "../../../api/access/accessApi";
import type { AccessList, ListedGroup, SystemGroup } from "../../../api/access/accessModel";
import { ALLOWED, refused } from "../../../api/access/decisionFixtures";
import type { AccessRefusal, Decision } from "../../../api/access/decisions";
import { listGivers } from "../../../api/groupsApi";
import type { ProjectSummary } from "../../../api/projectsApi";
import { readProjectSettings, type ProjectSettings } from "../../../api/settingsApi";
import i18n from "../../../i18n";
import { ProjectListContext, type ProjectListValue } from "../../../projects/projectContext";
import AddToProject from "./AddToProject";

// Spec: F127, "adding people to a project and giving them roles, findable by an administrator"; the
// behaviour of Project › Access › Add people for an existing account (accounts.md GS-3 to GS-5).
// The server decides on the project, the groups and the addition; what it would refuse is said
// before it can be asked.

vi.mock("../../../api/access/accessApi", async (original) => ({
  ...(await original()),
  readAccessList: vi.fn(),
  readPersonPanel: vi.fn(),
}));
vi.mock("../../../api/settingsApi", async (original) => ({ ...(await original()), readProjectSettings: vi.fn() }));
vi.mock("../../../api/groupsApi", async (original) => ({ ...(await original()), listGivers: vi.fn() }));

const BRUNO = { userId: "bruno", name: "Bruno Beispiel" };
const project = (projectId: string, name: string, installationOwned = false): ProjectSummary => ({
  projectId,
  name,
  installationOwned,
  basis: null,
});
const CHRONICLE = project("chronicle", "Fictional chronicle");
const LEDGER = project("ledger", "Fictional ledger");
const DMW = project("dmw", "DMW", true);
const CORE: Decision<AccessRefusal> = { refusal: "dmw_core", concern: "state", remedy: null, projectId: "dmw" };

const group = (
  groupId: string,
  name: string,
  system: SystemGroup | null = null,
  projectId: string | null = "chronicle",
): ListedGroup => ({
  groupId,
  name,
  parentId: null,
  projectId,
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
});
/** The chronicle's groups, the most powerful first, with an installation group it includes. */
const GROUPS = [
  group("administrators", "Administrators", "project_administrators"),
  group("contributors", "Contributors", "contributors"),
  group("staff", "Fictional staff", null, null),
  group("readers", "Readers", "readers"),
];

/** What the server holds and answers; each test changes what it is about. */
let decision: Decision<AccessRefusal>;
let isIn: string[];
let addable: string[];
let signsIn: boolean;
let newMemberGroup: string | null;
let refusesWrite: boolean;
let writes: string[];
let container: HTMLDivElement;
let root: Root;
const decisionsChanged = vi.fn();
const onCancel = vi.fn();

const list = (): AccessList => ({
  projectId: "chronicle",
  revision: 1,
  groups: GROUPS,
  includableGroupIds: [],
  givable: new Set(),
  itemKinds: [],
  people: isIn.length === 0 ? [] : [{ userId: BRUNO.userId, groupIds: isIn, itemCurations: [], paths: [] }],
  namedGroups: new Map(GROUPS.map((listed) => [listed.groupId, listed])),
  namedPeople: new Map(),
});
const projects: ProjectListValue = {
  projects: { status: "loaded", value: [CHRONICLE, LEDGER, DMW] },
  believed: () => null,
  readOverview: (projectId) =>
    Promise.resolve({ project: project(projectId, projectId), decisions: new Map([["manage_members", decision]]) }),
  projectVisited: () => undefined,
  mayChoose: () => true,
  reloadProjects: () => undefined,
  decisionsRevision: () => 0,
  decisionsChanged,
};
/** The window around the dialog: a project whose decisions changed is read again, as `ProjectProvider` does. */
function Window({ value }: { value: ProjectListValue }) {
  const [revision, setRevision] = useState(0);
  const announced = (projectId: string) => {
    decisionsChanged(projectId);
    setRevision((current) => current + 1);
  };
  return createElement(
    ProjectListContext.Provider,
    { value: { ...value, decisionsRevision: () => revision, decisionsChanged: announced } },
    createElement(AddToProject, { person: BRUNO, onCancel }),
  );
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  decision = ALLOWED;
  isIn = [];
  addable = ["administrators", "contributors", "staff", "readers"];
  signsIn = true;
  newMemberGroup = null;
  refusesWrite = false;
  writes = [];
  vi.mocked(readAccessList).mockImplementation(() => Promise.resolve(list()));
  vi.mocked(readPersonPanel).mockImplementation(() =>
    Promise.resolve({
      person: { userId: BRUNO.userId, displayName: BRUNO.name, email: "bruno@example.org", active: signsIn },
      lines: [],
      managers: [],
      namedGroups: new Map(),
      mayCurateItems: false,
      groupChanges: { addable, removable: [], kept: new Map() },
    }),
  );
  vi.mocked(readProjectSettings).mockImplementation(() =>
    Promise.resolve({ rules: { newMemberGroup } } as unknown as ProjectSettings),
  );
  vi.mocked(listGivers).mockResolvedValue(["Rita Lesefeld"]);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      await Promise.resolve();
      const path = new URL(url, "https://dmw.example").pathname;
      writes.push(`${init?.method ?? "GET"} ${path} ${typeof init?.body === "string" ? init.body : ""}`.trim());
      if (!refusesWrite) return new Response(null, { status: 204 });
      const problem = {
        type: "about:blank",
        title: "Forbidden",
        status: 403,
        detail: "Below your highest group only.",
        instance: path,
        code: "permission_denied",
        request_id: "fictional-request",
        details: { reason: "rank" },
      };
      return Response.json(problem, { status: 403, headers: { "Content-Type": "application/problem+json" } });
    }),
  );
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

const settle = () =>
  act(async () => {
    for (let turn = 0; turn < 8; turn += 1) await Promise.resolve();
  });
const open = async (value: ProjectListValue = projects) => {
  await act(async () => {
    root.render(createElement(Window, { value }));
    await Promise.resolve();
  });
  await settle();
};
const dialog = () => document.querySelector("[role=dialog]");
const fields = () => [...(dialog()?.querySelectorAll("select") ?? [])];
const optionsOf = (field: HTMLSelectElement | undefined) =>
  [...(field?.options ?? [])].map((option) => option.textContent);
const choose = async (field: HTMLSelectElement | undefined, value: string) => {
  await act(async () => {
    if (field === undefined) return;
    field.value = value;
    field.dispatchEvent(new Event("change", { bubbles: true }));
    await Promise.resolve();
  });
  await settle();
};
const button = (name: string) =>
  [...document.querySelectorAll("button")].find((candidate) => candidate.textContent === name);
const press = async (name: string) => {
  await act(async () => {
    button(name)?.click();
    await Promise.resolve();
  });
  await settle();
};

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

    expect(writes).toEqual(['POST /api/accounts/groups/readers/members {"user_id":"bruno"}']);
    expect(dialog()).toBeNull();
    expect(container.textContent).toContain("Bruno Beispiel is in Readers (Fictional chronicle).");
    await press("Undo");
    expect(writes[1]).toBe("DELETE /api/accounts/groups/readers/members/bruno");
    expect(decisionsChanged.mock.calls).toEqual([["chronicle"], ["chronicle"]]);
  });

  it("starts at the group the project's rule names, else at the least powerful one, saying why", async () => {
    newMemberGroup = "contributors";
    await open();
    await choose(fields()[0], "chronicle");
    expect(fields()[1]?.value).toBe("contributors");
    addable = ["readers"];
    await choose(fields()[0], "ledger");
    await choose(fields()[0], "chronicle");
    expect(fields()[1]?.value).toBe("readers");
    expect(dialog()?.textContent).toContain("You may not give Contributors, so this starts at Readers.");
  });

  it("starts at no group for someone who is in one there, and names it", async () => {
    isIn = ["readers"];
    addable = ["administrators", "contributors"];
    await open();
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).toContain("Bruno Beispiel is already in Readers here.");
    expect(optionsOf(fields()[1]).slice(1)).toEqual(["Administrators", "Contributors"]);
    expect(fields()[1]?.value).toBe("");
    expect(button("Add")?.disabled).toBe(true);
    await choose(fields()[1], "contributors");
    await press("Add");
    expect(writes).toEqual(['POST /api/accounts/groups/contributors/members {"user_id":"bruno"}']);
  });

  it.each([
    ["DMW's own project", CORE, "DMW's own project is read-only."],
    [
      "a project whose people the viewer may not manage",
      refused({ needs: "manage_people", holders: [], deciders: ["Rita Lesefeld"], canRequest: false }),
      "You need “Manage people and groups below your highest group”",
    ],
  ])("says why nobody is added to %s, and reads and names none of its groups", async (_, served, why) => {
    decision = served;
    await open();
    await choose(fields()[0], "dmw");
    expect(dialog()?.textContent).toContain(why);
    expect(fields()).toHaveLength(1);
    expect(button("Add")?.disabled).toBe(true);
    expect(readAccessList).not.toHaveBeenCalled();
    expect(readPersonPanel).not.toHaveBeenCalled();
  });

  it.each([
    [
      "is in every group",
      () => {
        isIn = ["administrators", "contributors", "readers"];
      },
      "Bruno Beispiel is in every group of this project already.",
    ],
    [
      "can't sign in any more",
      () => {
        signsIn = false;
      },
      "Bruno Beispiel can't sign in at the moment",
    ],
    [
      "could only be given what the viewer may not give",
      () => undefined,
      "There is no group here you may give.Rita Lesefeld can add people.",
    ],
  ])("says why there is no group for someone who %s", async (_, arrange, why) => {
    addable = [];
    arrange();
    await open();
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).toContain(why);
    expect(fields()).toHaveLength(1);
    expect(button("Add")?.disabled).toBe(true);
  });

  it("keeps the dialog with the refusal of a late Add, and shows the project as it is now", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    refusesWrite = true;
    addable = ["contributors"];
    await press("Add");
    expect(dialog()?.querySelector("[role=alert]")).not.toBeNull();
    expect(optionsOf(fields()[1])).toEqual(["Contributors"]);
    expect(container.textContent).not.toContain("Undo");
    // Even the right to manage people there may be gone.
    decision = CORE;
    await press("Add");
    expect(dialog()?.textContent).toContain("DMW's own project is read-only.");
    expect(fields()).toHaveLength(1);
  });

  it("lists no project the window doesn't let the viewer open", async () => {
    await open({ ...projects, mayChoose: (candidate) => !candidate.installationOwned });
    expect(optionsOf(fields()[0])).toEqual(["Choose a project", "Fictional chronicle", "Fictional ledger"]);
  });

  it("drops an answer about a project no longer chosen", async () => {
    let answerChronicle: (value: AccessList) => void = () => undefined;
    vi.mocked(readAccessList).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          answerChronicle = resolve;
        }),
    );
    await open();
    await choose(fields()[0], "chronicle");
    decision = CORE;
    await choose(fields()[0], "dmw");
    await act(async () => {
      answerChronicle(list());
      await Promise.resolve();
    });
    await settle();
    expect(fields()).toHaveLength(1);
    expect(dialog()?.textContent).toContain("DMW's own project is read-only.");
  });
});
