// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listContentVersions, listWorkflows } from "../../../api/content/workflowsApi";
import { postMessage, requestTurn, startThread } from "../../../api/threads/threadsApi";
import { preparationPath } from "./intentAddress";
import type { ThreadIntent } from "./threadIntent";
import ThreadPreparationPage from "./ThreadPreparationPage";

const workspace = vi.hoisted(() => ({ query: new URLSearchParams(), open: vi.fn(), close: vi.fn() }));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../shell/workspace", () => ({
  usePaneQuery: () => [workspace.query, vi.fn()],
  useWorkspace: () => ({ tab: "tab-1", isActive: true, open: workspace.open, close: workspace.close, setTitle: vi.fn() }),
}));
vi.mock("../../sources/corpus/corpusSelectionContext", () => ({ useCorpusSelection: () => ({ selectedCorpus: null }) }));
vi.mock("../../../api/content/workflowsApi", () => ({
  listContentVersions: vi.fn().mockResolvedValue([{ commit: "model", committedAt: "2026-10-21T12:00:00Z", message: "Model" }]),
  listWorkflows: vi.fn().mockResolvedValue({ version: "project@model", workflows: [{ reference: "wf@1", name: "Fictional Workflow", description: "", stepCount: 2, readsSourceVersion: false, runsInProject: true, outputTypes: [], purpose: null, library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", kindOf: null }] }),
  openProjectContent: vi.fn(),
}));
vi.mock("../../../api/threads/threadsApi", async () => ({
  newClientKey: () => "fresh-key",
  listThreads: vi.fn().mockResolvedValue([]),
  readThread: vi.fn(),
  startThread: vi.fn().mockResolvedValue({ threadId: "thread-1" }),
  postMessage: vi.fn().mockResolvedValue({}),
  requestTurn: vi.fn().mockResolvedValue({}),
  prepareStart: vi.fn().mockResolvedValue((await import("./preparedFixtures")).preparedWorkflow("edit")),
  forkThread: vi.fn(),
}));
vi.mock("../data/threadListEvents", () => ({ notifyThreadListChanged: vi.fn() }));
// The server's answer that these fictional Workflows need no LLM (Sol R3 S9).
vi.mock("../../../api/threads/routeOptions", async (original) => ({
  ...await original(),
  listStartRouteOptions: vi.fn(() => Promise.resolve({ reportReceivedAt: null, overridesUsed: [], options: [], workspaceFileSteps: [], suggestedPermissionProfile: "fictional-profile", needsRoute: false })),
}));
vi.mock("../../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../../api/userPreferencesApi");
  return { useUserPreferences: () => ({ status: "loaded", saving: false, preferences: DEFAULT_USER_PREFERENCES }), changePreferences: vi.fn() };
});

let container: HTMLDivElement;
let root: Root;

async function show(intent: ThreadIntent, requestKey = "request-1"): Promise<void> {
  const path = preparationPath({ intent, requestKey });
  workspace.query = new URLSearchParams(path.slice(path.indexOf("?")));
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(ThreadPreparationPage)));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

/** Start waits for the server's preparation of the start (F101): until it answers, within a bound. */
async function preparedStart(): Promise<HTMLButtonElement> {
  for (let waited = 0; waited < 3000 && button("threads.prepare.run.start").disabled; waited += 50) {
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 50)); });
  }
  return button("threads.prepare.run.start");
}

function button(label: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) throw new Error(`no button ${label}`);
  return found;
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  vi.unstubAllGlobals();
});

it("opening a preparation creates nothing; Start creates the Thread once, by the preparation's key, and opens it here", async () => {
  await show({ kind: "run", projectId: "fictional-project", returnTo: "/workflows/wf@1", workflow: "wf@1", entries: [], corpusVersion: null });
  expect(startThread).not.toHaveBeenCalled();
  const start = await preparedStart();
  await act(async () => {
    start.click();
    start.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ projectId: "fictional-project", workflow: "wf@1", clientRequestId: "request-1" }));
  expect(workspace.open).toHaveBeenCalledExactlyOnceWith("/threads/thread-1");
});

it("starts on the model version the intent names, not the newest", async () => {
  // Spec: a document's presentation's Render… renders the version it shows (F11; review R2).
  const versions = [
    { reference: "project@newer", commit: "newer", committedAt: "2026-10-22T12:00:00Z", message: "Newer" },
    { reference: "project@older", commit: "older", committedAt: "2026-10-21T12:00:00Z", message: "Older" },
  ];
  vi.mocked(listContentVersions).mockResolvedValueOnce(versions as unknown as Awaited<ReturnType<typeof listContentVersions>>);
  vi.mocked(listWorkflows).mockImplementation((_project, commit) => Promise.resolve({
    version: `project@${String(commit)}`,
    workflows: [{ reference: "wf@1", name: "Fictional Workflow", description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, outputTypes: [], purpose: null, library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", kindOf: null }],
  }));
  await show({ kind: "run", projectId: "fictional-project", returnTo: "/documents/fictional-document@1", workflow: "wf@1", entries: [], corpusVersion: null, contentVersion: "project@older" });
  const start = await preparedStart();
  await act(async () => {
    start.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(startThread).toHaveBeenCalledOnce();
  expect(vi.mocked(startThread).mock.calls[0]?.[0].bindings.content_version).toBe("project@older");
});

it("asks the agent in a free Thread: the prepared message is sent once the Thread exists", async () => {
  await show({ kind: "edit", projectId: "fictional-project", returnTo: "/items/step-1@a", itemKind: "step", item: "step-1@a", name: "Annotate" });
  await act(async () => {
    button("threads.prepare.run.start").click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ workflow: null, clientRequestId: "request-1" }));
  expect(postMessage).toHaveBeenCalledExactlyOnceWith("thread-1", expect.objectContaining({ text: "authoring.ask.aboutItem", clientMessageId: "request-1-message" }));
});

it("closing beside the context closes its tab and starts nothing", async () => {
  await show({ kind: "run", projectId: "fictional-project", returnTo: "/documents/letter-1@v1", workflow: null, entries: [], corpusVersion: null });
  await act(async () => { container.querySelector<HTMLButtonElement>('button[aria-label="threads.prepare.close"]')?.click(); await Promise.resolve(); });
  expect(workspace.close).toHaveBeenCalledOnce();
  expect(startThread).not.toHaveBeenCalled();
});

it("a second preparation in the same tab starts from its own intent, not the first one's", async () => {
  const letter = (id: string) => ({ document: { documentId: id, version: "v1" }, label: id });
  await show({ kind: "run", projectId: "fictional-project", returnTo: "/documents/a@v1", workflow: null, entries: [letter("a")], corpusVersion: "letters@c1" }, "request-a");
  await show({ kind: "run", projectId: "fictional-project", returnTo: "/documents/b@v1", workflow: null, entries: [letter("b")], corpusVersion: "letters@c1" }, "request-b");
  await act(async () => {
    button("threads.prepare.run.start").click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ clientRequestId: "request-b", bindings: expect.objectContaining({ subject: "b@v1" }) as unknown }));
});

it("edits by hand in a Thread of the listed \"Edit an item\", from the listing it has, never the bare form (ADR-0031 D2)", async () => {
  vi.mocked(listWorkflows).mockResolvedValueOnce({
    version: "project@model",
    workflows: [{ reference: "edit@1", name: "Edit an item", description: "", stepCount: 3, readsSourceVersion: false, runsInProject: true, outputTypes: [], purpose: "edit_item", library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", kindOf: null }],
  });
  vi.mocked(startThread).mockResolvedValueOnce({ threadId: "thread-2", workflowProgress: { edit: "due", review: "pending" } } as never);
  await show({ kind: "edit", projectId: "fictional-project", returnTo: "/items/step-1@a", itemKind: "step", item: "step-1@a", name: "Annotate" });
  // A shipped single-job Workflow is no general choice; "by hand" starts it.
  expect([...container.querySelectorAll("label")].some((label) => label.textContent.includes("Edit an item"))).toBe(false);
  await act(async () => {
    [...container.querySelectorAll("label")].find((label) => label.textContent.includes("threads.prepare.author.byHand"))?.click();
    await Promise.resolve();
  });
  await act(async () => {
    button("threads.prepare.run.start").click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ workflow: "edit@1", clientRequestId: "request-1" }));
  expect(requestTurn).toHaveBeenCalledExactlyOnceWith("thread-2", expect.objectContaining({ stepKey: "edit", inputValues: { item: "step-1@a" } }));
  expect(workspace.open).toHaveBeenCalledExactlyOnceWith("/threads/thread-2");
});


it("offers no bare form for an edit by hand when \"Edit an item\" is not listed (ADR-0037 D6, E-1)", async () => {
  vi.mocked(listWorkflows).mockResolvedValueOnce({ version: "project@model", workflows: [] });
  await show({ kind: "edit", projectId: "fictional-project", returnTo: "/items/step-1@a", itemKind: "step", item: "step-1@a", name: "Annotate" });
  expect([...container.querySelectorAll("label")].some((label) => label.textContent.includes("threads.prepare.author.byHand"))).toBe(false);
  expect(workspace.open).not.toHaveBeenCalled();
});
