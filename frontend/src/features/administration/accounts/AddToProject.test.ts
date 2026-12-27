// @vitest-environment happy-dom
import { act, createElement, useEffect, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readAccessList, readPersonPanel } from "../../../api/access/accessApi";
import type { AccessList, ListedGroup, SystemGroup } from "../../../api/access/accessModel";
import { ALLOWED, refused } from "../../../api/access/decisionFixtures";
import type { AccessRefusal, Decision } from "../../../api/access/decisions";
import { listGivers } from "../../../api/groupsApi";
import { listProjects, readProject, type ProjectSummary } from "../../../api/projectsApi";
import { readProjectSettings, type ProjectSettings } from "../../../api/settingsApi";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { useProjectList } from "../../../projects/projectContext";
import ProjectProvider from "../../../projects/ProjectProvider";
import { useAccessChanges } from "../../access";
import AddToProject from "./AddToProject";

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
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: {} }) }));
/** Whether the viewer is the installation's administrator, whom the window lets open DMW's own project. */
let administrator = true;
vi.mock("../../../session/sessionMachine", async () => {
  const fixtures = await import("../../../api/access/decisionFixtures");
  return { sessionDecision: () => (administrator ? fixtures.ALLOWED : fixtures.refused()) };
});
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
const notReadable = () =>
  new UiErrorException({
    kind: "problem",
    problem: {
      type: "",
      title: "",
      status: 403,
      detail: "",
      instance: "",
      code: "permission_denied",
      requestId: "",
      details: { action: "read_project", refusal: "missing_permission", concern: "viewer", remedy: null },
    },
  });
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
let served: readonly ProjectSummary[];
let decision: Decision<AccessRefusal>;
let isIn: string[];
let addable: string[];
let signsIn: boolean;
let newMemberGroup: string | null;
let refusesWrite: boolean;
/** What a refused write says, as the server's problem details carry it. */
let refusalDetails: Record<string, unknown>;
let writes: string[];
let container: HTMLDivElement;
let root: Root;
let window_: ReturnType<typeof useProjectList>;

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
/** The page as far as the dialog needs it: the window's projects, and the changes that outlive the dialog. */
function Page() {
  const list = useProjectList();
  useEffect(() => {
    window_ = list;
  }, [list]);
  const [readBack, setReadBack] = useState({});
  const changes = useAccessChanges(() => {
    setReadBack({});
  }, readBack);
  const [adding, setAdding] = useState(true);
  if (!adding) return changes.feedback;
  return createElement(AddToProject, {
    person: BRUNO,
    changes,
    onClose: () => {
      changes.clear();
      setAdding(false);
    },
  });
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  administrator = true;
  served = [CHRONICLE, LEDGER, DMW];
  decision = ALLOWED;
  vi.mocked(listProjects).mockImplementation(() => Promise.resolve(served));
  // List and overview agree, as the server's do: a project the viewer may not read is refused.
  vi.mocked(readProject).mockImplementation((projectId) => {
    const known = served.find((listed) => listed.projectId === projectId);
    return known === undefined
      ? Promise.reject(notReadable())
      : Promise.resolve({ project: known, decisions: new Map([["manage_members", decision]]) });
  });
  isIn = [];
  addable = ["administrators", "contributors", "staff", "readers"];
  signsIn = true;
  newMemberGroup = null;
  refusesWrite = false;
  refusalDetails = { reason: "rank" };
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
        details: refusalDetails,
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
    for (let turn = 0; turn < 20; turn += 1) await Promise.resolve();
  });
const open = async () => {
  await act(async () => {
    root.render(createElement(ProjectProvider, { workedIn: null, children: createElement(Page) }));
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
    // The project's other pages in the window read again who may do what there, after each change.
    const revision = window_.decisionsRevision("chronicle");
    await press("Undo");
    expect(window_.decisionsRevision("chronicle")).toBe(revision + 1);
    expect(writes[1]).toBe("DELETE /api/accounts/groups/readers/members/bruno");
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
    // Also where the project's newcomers start at a group this person could be given.
    newMemberGroup = "contributors";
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
  ])("says why nobody is added to %s, and reads and names none of its groups", async (_, answer, why) => {
    decision = answer;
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
    administrator = false;
    await open();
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

  it("lets go of a project that went out of reach while the dialog is open, with its groups' names", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    expect(button("Add")?.disabled).toBe(false);
    served = [LEDGER, DMW];
    await act(async () => {
      window_.reloadProjects();
      await Promise.resolve();
    });
    await settle();
    expect(dialog()?.textContent).toContain("You can't open this project");
    expect(optionsOf(fields()[0])).toEqual(["Choose a project", "Fictional ledger", "DMW"]);
    expect(fields()).toHaveLength(1);
    expect(dialog()?.textContent).not.toContain("Readers");
    expect(button("Add")?.disabled).toBe(true);
  });

  it("asks again who may manage a project the window has read before", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    expect(fields()).toHaveLength(2);
    await choose(fields()[0], "ledger");
    decision = refused({ needs: "manage_people", holders: [], deciders: ["Rita Lesefeld"], canRequest: false });
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).toContain("You need “Manage people and groups below your highest group”");
    expect(fields()).toHaveLength(1);
  });

  // An answer counts only for the moment it was asked at: while the next is awaited, nothing older is offered or said.
  it("offers nothing and names nobody from an older answer while a project is asked again", async () => {
    decision = refused({
      needs: "manage_people",
      holders: [{ name: "Fictional keepers", system: null }],
      deciders: ["Rita Lesefeld"],
      canRequest: false,
    });
    await open();
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).toContain("Rita Lesefeld");
    decision = ALLOWED;
    await choose(fields()[0], "ledger");
    vi.mocked(readProject).mockImplementation(() => new Promise(() => undefined));
    await choose(fields()[0], "chronicle");
    expect(dialog()?.textContent).not.toMatch(/Rita Lesefeld|Fictional keepers/);
    expect(fields()).toHaveLength(1);
    expect(button("Add")?.disabled).toBe(true);
  });

  it("doesn't offer the group just refused until the server has answered anew", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    refusesWrite = true;
    vi.mocked(readPersonPanel).mockImplementation(() => new Promise(() => undefined));
    await press("Add");
    expect(dialog()?.querySelector("[role=alert]")).not.toBeNull();
    expect(fields()).toHaveLength(1);
    expect(button("Add")?.disabled).toBe(true);
  });

  it.each([
    [
      "goes out of reach",
      async () => {
        served = [LEDGER, DMW];
        await act(async () => {
          window_.reloadProjects();
          await Promise.resolve();
        });
        await settle();
      },
    ],
    ["is left for another", () => choose(fields()[0], "ledger")],
  ])("lets go of a refusal, and whom it names, once its project %s", async (_, leave) => {
    await open();
    await choose(fields()[0], "chronicle");
    refusesWrite = true;
    refusalDetails = {
      action: "manage_members",
      refusal: "missing_permission",
      concern: "viewer",
      remedy: {
        needs: "manage_people",
        holders: ["Fictional keepers"],
        holder_groups: [{ name: "Fictional keepers", system: null }],
        deciders: ["Rita Lesefeld"],
        can_request: false,
      },
    };
    await press("Add");
    expect(dialog()?.textContent).toContain("Rita Lesefeld");
    await leave();
    expect(dialog()?.textContent).not.toMatch(/Rita Lesefeld|Fictional keepers/);
  });

  it("can't be closed while the addition is written", async () => {
    await open();
    await choose(fields()[0], "chronicle");
    vi.mocked(fetch).mockImplementation(() => new Promise(() => undefined));
    await press("Add");
    expect(button("Cancel")?.disabled).toBe(true);
    await act(async () => {
      dialog()?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      await Promise.resolve();
    });
    expect(dialog()).not.toBeNull();
  });
});
