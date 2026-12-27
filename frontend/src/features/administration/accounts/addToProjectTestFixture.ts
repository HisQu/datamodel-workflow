import { act, createElement, useEffect, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { vi } from "vitest";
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

import { sessionDecision } from "../../../session/sessionMachine";

/**
 * The world of adding an account to a project, for its specs: a fictional viewer, three projects and one of
 * them with its groups, as the server would answer them. The dialog stands on the window's real project provider
 * and the page's real change runner. A spec mocks the API modules itself (`vi.mock` holds for its own file).
 */
export const BRUNO = { userId: "bruno", name: "Bruno Beispiel" };
const project = (projectId: string, name: string, installationOwned = false): ProjectSummary => ({
  projectId,
  name,
  installationOwned,
  basis: null,
});
export const CHRONICLE = project("chronicle", "Fictional chronicle");
export const LEDGER = project("ledger", "Fictional ledger");
export const DMW = project("dmw", "DMW", true);
/** The server's refusal of a read in a project the viewer may not read. */
export const notReadable = () =>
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
export const CORE: Decision<AccessRefusal> = { refusal: "dmw_core", concern: "state", remedy: null, projectId: "dmw" };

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
export const world = {
  /** Whether the viewer is the installation's administrator, whom the window lets open DMW's own project. */
  administrator: true,
  served: [] as readonly ProjectSummary[],
  decision: ALLOWED,
  isIn: [] as string[],
  addable: [] as string[],
  signsIn: true,
  newMemberGroup: null as string | null,
  refusesWrite: false,
  /** What a refused write says, as the server's problem details carry it. */
  refusalDetails: {} as Record<string, unknown>,
  writes: [] as string[],
  /** The window's projects, as any page under its provider has them. */
  window: null as ReturnType<typeof useProjectList> | null,
};
let container: HTMLDivElement;
let root: Root;

export const list = (): AccessList => ({
  projectId: "chronicle",
  revision: 1,
  groups: GROUPS,
  includableGroupIds: [],
  givable: new Set(),
  itemKinds: [],
  people: world.isIn.length === 0 ? [] : [{ userId: BRUNO.userId, groupIds: world.isIn, itemCurations: [], paths: [] }],
  namedGroups: new Map(GROUPS.map((listed) => [listed.groupId, listed])),
  namedPeople: new Map(),
});
/** The page as far as the dialog needs it: the window's projects, and the changes that outlive the dialog. */
function Page() {
  const projects = useProjectList();
  useEffect(() => {
    world.window = projects;
  }, [projects]);
  const [readBack, setReadBack] = useState({});
  const changes = useAccessChanges(() => {
    setReadBack({});
  }, readBack);
  const [open, setOpen] = useState(true);
  return createElement(AddToProject, {
    person: BRUNO,
    changes,
    open,
    onClose: () => {
      setOpen(false);
    },
  });
}

export async function startWorld() {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  world.administrator = true;
  world.served = [CHRONICLE, LEDGER, DMW];
  world.decision = ALLOWED;
  vi.mocked(listProjects).mockImplementation(() => Promise.resolve(world.served));
  // List and overview agree, as the server's do: a project the viewer may not read is refused.
  vi.mocked(readProject).mockImplementation((projectId) => {
    const known = world.served.find((listed) => listed.projectId === projectId);
    return known === undefined
      ? Promise.reject(notReadable())
      : Promise.resolve({ project: known, decisions: new Map([["manage_members", world.decision]]) });
  });
  world.isIn = [];
  world.addable = ["administrators", "contributors", "staff", "readers"];
  world.signsIn = true;
  world.newMemberGroup = null;
  world.refusesWrite = false;
  world.refusalDetails = { reason: "rank" };
  world.writes = [];
  vi.mocked(readAccessList).mockImplementation(() => Promise.resolve(list()));
  vi.mocked(readPersonPanel).mockImplementation(() =>
    Promise.resolve({
      person: { userId: BRUNO.userId, displayName: BRUNO.name, email: "bruno@example.org", active: world.signsIn },
      lines: [],
      managers: [],
      namedGroups: new Map(),
      mayCurateItems: false,
      groupChanges: { addable: world.addable, removable: [], kept: new Map() },
    }),
  );
  vi.mocked(readProjectSettings).mockImplementation(() =>
    Promise.resolve({ rules: { newMemberGroup: world.newMemberGroup } } as ProjectSettings),
  );
  vi.mocked(listGivers).mockResolvedValue(["Rita Lesefeld"]);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      await Promise.resolve();
      const path = new URL(url, "https://dmw.example").pathname;
      world.writes.push(`${init?.method ?? "GET"} ${path} ${typeof init?.body === "string" ? init.body : ""}`.trim());
      if (!world.refusesWrite) return new Response(null, { status: 204 });
      const problem = {
        type: "about:blank",
        title: "Forbidden",
        status: 403,
        detail: "Below your highest group only.",
        instance: path,
        code: "permission_denied",
        request_id: "fictional-request",
        details: world.refusalDetails,
      };
      return Response.json(problem, { status: 403, headers: { "Content-Type": "application/problem+json" } });
    }),
  );
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  vi.mocked(sessionDecision).mockImplementation(() => (world.administrator ? ALLOWED : refused()));
}
export async function endWorld() {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
}

export const settle = () =>
  act(async () => {
    for (let turn = 0; turn < 20; turn += 1) await Promise.resolve();
  });
export const open = async () => {
  await act(async () => {
    root.render(createElement(ProjectProvider, { workedIn: null, children: createElement(Page) }));
    await Promise.resolve();
  });
  await settle();
};
/** The dialog stands in the page's body, beside the element the page is mounted in. */
export const dialog = () => document.body.querySelector("[role=dialog]");
export const fields = () => [...(dialog()?.querySelectorAll("select") ?? [])];
export const optionsOf = (field: HTMLSelectElement | undefined) =>
  [...(field?.options ?? [])].map((option) => option.textContent);
export const choose = async (field: HTMLSelectElement | undefined, value: string) => {
  await act(async () => {
    if (field === undefined) return;
    field.value = value;
    field.dispatchEvent(new Event("change", { bubbles: true }));
    await Promise.resolve();
  });
  await settle();
};
export const button = (name: string) =>
  [...document.body.querySelectorAll("button")].find((candidate) => candidate.textContent === name);
export const press = async (name: string) => {
  await act(async () => {
    button(name)?.click();
    await Promise.resolve();
  });
  await settle();
};
/** What the page shows apart from the dialog. */
export const pageText = () => container.textContent;
/** The viewer's access to `projects` alone is left, as another person's change makes it, and the window learns it. */
export const reachOnly = async (...projects: readonly ProjectSummary[]) => {
  world.served = projects;
  await act(async () => {
    world.window?.reloadProjects();
    await Promise.resolve();
  });
  await settle();
};
