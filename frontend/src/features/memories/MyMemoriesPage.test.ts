// @vitest-environment happy-dom
// Spec: A-B18 (memory.md MEM-7): My memories shows the person's memories of every project they can open, with no
// project chosen. A-B17 (MEM-5): Delete asks first, here and in a Thread's memories. Fictional data only.
import { act, createElement, useEffect, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { refused } from "../../api/access/decisionFixtures";
import { listProjects, readProject, type ProjectSummary } from "../../api/projectsApi";
import type { Memory } from "../../api/threads/memoriesApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import { rememberLastProject } from "../../projects/lastProject";
import { useProjectList } from "../../projects/projectContext";
import ProjectProvider from "../../projects/ProjectProvider";
import { notifyMemoriesChanged } from "./memoryEvents";
import MyMemoriesPage from "./MyMemoriesPage";
import ThreadMemories from "./ThreadMemories";

const api = vi.hoisted(() => ({ listOwnMemories: vi.fn(), listMemories: vi.fn(), deleteMemory: vi.fn() }));
vi.mock("../../api/threads/memoriesApi", () => api);
vi.mock("../../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../../session/sessionContext", () => ({ useSession: () => ({ session: null }) }));
vi.mock("../../session/sessionMachine", () => ({ sessionDecision: () => refused() }));
vi.mock("../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: ReactNode }) =>
    createElement("a", { href: route }, children),
}));

const memory = (projectId: string, title: string, state: Memory["state"] = "active"): Memory => ({
  memoryId: title,
  projectId,
  ownerUserId: "ada",
  title,
  note: null,
  reason: null,
  origin: "person",
  state,
  lastUsedAt: null,
  useCount: 0,
  sources: [{ entry: "run-1#2", threadTitle: "Calendar", text: "follow the Julian calendar" }],
  mayChange: true,
  mayConfirm: false,
  keptIn: "run-2",
  attachedTo: null,
});
const project = (projectId: string, name: string): ProjectSummary => ({
  projectId,
  name,
  installationOwned: false,
  basis: null,
});
const CHRONICLE = project("chronicle", "Fictional chronicle");
const LEDGER = project("ledger", "Fictional ledger");

const REFUSED = new UiErrorException({
  kind: "problem",
  problem: {
    type: "urn:dmw:error:permission_denied",
    title: "",
    status: 403,
    detail: "",
    instance: "",
    code: "permission_denied",
    requestId: "",
    details: {},
  },
});

/** Reads the window's project list again, as a rename or a restored project does in another pane. */
let reloadProjects: () => void = () => undefined;
/** Another page of the window reads the chronicle's overview. */
let readChronicle: () => void = () => undefined;
function Reloader() {
  const list = useProjectList();
  useEffect(() => {
    reloadProjects = list.reloadProjects;
    readChronicle = () => {
      list.readOverview("chronicle", 1, new AbortController().signal).catch(() => undefined);
    };
  }, [list.reloadProjects, list.readOverview]);
  return null;
}
/** The page in the real window's project list, `open` its projects, and in no project. */
const page = (...open: ProjectSummary[]) => {
  vi.mocked(listProjects).mockResolvedValue(open);
  return createElement(ProjectProvider, {
    workedIn: null,
    children: [createElement(Reloader, { key: "reloader" }), createElement(MyMemoriesPage, { key: "page" })],
  });
};

let stored: Memory[];
let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  await i18n.changeLanguage("en");
  stored = [memory("chronicle", "Julian dates"), memory("ledger", "Pence and shillings")];
  api.listOwnMemories.mockImplementation((state: string) =>
    Promise.resolve(stored.filter((own) => own.state === state)),
  );
  api.listMemories.mockImplementation(
    (_project: string, _state: null, _signal: AbortSignal, thread: { keptIn?: string }) =>
      Promise.resolve(thread.keptIn === undefined ? [] : stored.slice(0, 1)),
  );
  api.deleteMemory.mockImplementation((_project: string, memoryId: string) => {
    stored = stored.filter((own) => own.memoryId !== memoryId);
    return Promise.resolve();
  });
  host = document.body.appendChild(document.createElement("div"));
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  localStorage.clear();
  vi.unstubAllGlobals();
});

const settle = (action: () => void) =>
  act(async () => {
    action();
    for (let round = 0; round < 6; round++) await new Promise((resolve) => setTimeout(resolve, 0));
  });
const show = (page: ReactNode) =>
  settle(() => {
    root.render(page);
  });
const headings = () => [...host.querySelectorAll("h3")].map((heading) => heading.textContent);
const dialog = () => document.querySelector("[role=dialog]");
const press = (label: string, within: ParentNode = host) => {
  const found = [...within.querySelectorAll("button")].find((button) => button.textContent === label);
  if (found === undefined) throw new Error(`No button ${label}`);
  return settle(() => {
    found.click();
  });
};
const inDialog = (label: string) => press(label, dialog() ?? document.createElement("div"));

describe("My memories, with no project chosen", () => {
  it("shows every project's memories, the one last worked in first, each linking into its own project", async () => {
    rememberLastProject("ledger");
    await show(page(CHRONICLE, LEDGER));
    expect(headings()).toEqual(["Fictional ledger", "Fictional chronicle"]);
    const links = [...host.querySelectorAll("a")].map((link) => link.getAttribute("href"));
    expect(links).toEqual(
      ["ledger", "chronicle"].flatMap((id) => [`/p/${id}/threads/run-2`, `/p/${id}/threads/run-1`]),
    );
  });

  it("drops a project the window's list no longer holds, and reads again when a memory changes", async () => {
    await show(page(CHRONICLE, LEDGER));
    vi.mocked(listProjects).mockResolvedValue([CHRONICLE]);
    await settle(reloadProjects);
    expect(headings()).toEqual(["Fictional chronicle"]);
    expect(host.textContent).not.toContain("Pence and shillings");
    stored = [];
    await settle(notifyMemoriesChanged);
    expect(host.textContent).toContain(i18n.t("memories.empty"));
  });

  // Spec: review round 1: a project restored, or given again, brings its memories without the page being opened anew.
  it("reads for a project the window learns is open", async () => {
    const [own, regained] = stored;
    stored = own === undefined ? [] : [own];
    await show(page(CHRONICLE));
    stored = own === undefined || regained === undefined ? [] : [own, regained];
    vi.mocked(listProjects).mockResolvedValue([CHRONICLE, LEDGER]);
    await settle(reloadProjects);
    expect(headings()).toEqual(["Fictional chronicle", "Fictional ledger"]);
  });

  // Spec: review round 1: the window's list read again, or failing, takes neither a draft nor a question away.
  it("keeps a draft and an open question while the project list is read again, and when that fails", async () => {
    await show(page(CHRONICLE));
    await press("Edit");
    await press("Delete");
    let fail: (error: Error) => void = () => undefined;
    vi.mocked(listProjects).mockImplementation(() => new Promise((_resolve, reject) => (fail = reject)));
    const kept = () => [host.querySelector("input")?.value, dialog() !== null];
    await settle(reloadProjects);
    expect(kept()).toEqual(["Julian dates", true]);
    await settle(() => {
      fail(new TypeError("offline"));
    });
    expect(kept()).toEqual(["Julian dates", true]);
  });

  // Spec: the threat model's harm 2 on the page: it follows the window's verdict, also between two lists.
  it("drops a project another page is refused while the project list is still being read again", async () => {
    await show(page(CHRONICLE, LEDGER));
    vi.mocked(listProjects).mockImplementation(() => new Promise(() => undefined));
    vi.mocked(readProject).mockRejectedValue(REFUSED);
    await settle(reloadProjects);
    expect(headings()).toEqual(["Fictional chronicle", "Fictional ledger"]);
    await settle(readChronicle);
    expect(headings()).toEqual(["Fictional ledger"]);
  });
});

const places: [string, () => ReactNode][] = [
  ["My memories", () => page(CHRONICLE)],
  [
    "a Thread's memories",
    () => createElement(ThreadMemories, { projectId: "chronicle", threadId: "run-2", revision: 0, reviewedHere: null }),
  ],
];
describe.each(places)("Delete in %s", (_place, shown) => {
  it("asks first: Cancel keeps the memory, and only the question's own Delete deletes it", async () => {
    await show(shown());
    await press("Delete");
    expect(api.deleteMemory).not.toHaveBeenCalled();
    expect(dialog()?.textContent).toContain(i18n.t("memories.delete.final"));
    expect(dialog()?.textContent).toContain(i18n.t("memories.delete.retireInstead"));
    await inDialog("Cancel");
    expect(dialog()).toBeNull();
    expect(host.textContent).toContain("Julian dates");
    expect(api.deleteMemory).not.toHaveBeenCalled();

    await press("Delete");
    await inDialog("Delete");
    expect(api.deleteMemory).toHaveBeenCalledExactlyOnceWith("chronicle", "Julian dates");
    expect(host.textContent).not.toContain("Julian dates");
  });
});

it("doesn't offer Retire instead for a memory that is retired already", async () => {
  stored = [memory("chronicle", "Julian dates", "retired")];
  await show(page(CHRONICLE));
  await press("Retired");
  await press("Delete");
  expect(dialog()?.textContent).toContain(i18n.t("memories.delete.final"));
  expect(dialog()?.textContent).not.toContain(i18n.t("memories.delete.retireInstead"));
});
