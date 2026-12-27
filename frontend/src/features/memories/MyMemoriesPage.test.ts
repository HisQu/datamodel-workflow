// @vitest-environment happy-dom
// Spec: A-B18 (memory.md MEM-7): My memories shows the person's memories of every project they can open, with no
// project chosen. A-B17 (MEM-5): Delete asks first, here and in a Thread's memories. Fictional data only.
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Memory } from "../../api/threads/memoriesApi";
import i18n from "../../i18n";
import { rememberLastProject } from "../../projects/lastProject";
import type { ProjectContextValue } from "../../projects/projectContext";
import { inProjects } from "../../projects/projectContextFixture";
import { notifyMemoriesChanged } from "./memoryEvents";
import MyMemoriesPage from "./MyMemoriesPage";
import ThreadMemories from "./ThreadMemories";

const api = vi.hoisted(() => ({ listOwnMemories: vi.fn(), listMemories: vi.fn(), deleteMemory: vi.fn() }));
vi.mock("../../api/threads/memoriesApi", () => api);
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
const project = (projectId: string, name: string) => ({ projectId, name, installationOwned: false, basis: null });
const CHRONICLE = project("chronicle", "Fictional chronicle");
const LEDGER = project("ledger", "Fictional ledger");

/** Outside every project, as the profile is: the window's list, and no project chosen. */
const outside = (...open: ReturnType<typeof project>[]): ProjectContextValue => ({
  projects: { status: "loaded", value: open },
  selectedProjectId: null,
  selectedProject: null,
  mayChoose: () => true,
  reloadProjects: () => undefined,
  refreshSelectedProject: () => undefined,
});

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
    for (let round = 0; round < 6; round++) await Promise.resolve();
  });
const show = (page: ReactNode) =>
  settle(() => {
    root.render(page);
  });
const page = (...open: ReturnType<typeof project>[]) => inProjects(createElement(MyMemoriesPage), outside(...open));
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
    await show(page(CHRONICLE));
    expect(host.textContent).not.toContain("Pence and shillings");
    stored = [];
    await settle(notifyMemoriesChanged);
    expect(host.textContent).toContain(i18n.t("memories.empty"));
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
