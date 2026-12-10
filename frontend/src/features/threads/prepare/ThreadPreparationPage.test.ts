// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement, useContext } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ChangeSetStepContext } from "../../processAuthoring/draft/changeSetStep";
import { allowing } from "../../../api/access/decisionFixtures";
import { listContentVersions, listWorkflows, listWorkflowsGiving } from "../../../api/content/workflowsApi";
import { inChosenProject } from "../../../projects/projectContextFixture";
import { answerHumanStep, postMessage, requestTurn, startThread } from "../../../api/threads/threadsApi";
import { preparationPath } from "./intentAddress";
import { readPreparedAnswer } from "./preparedAnswer";
import type { ThreadIntent } from "./threadIntent";
import ThreadPreparationPage from "./ThreadPreparationPage";

const workspace = vi.hoisted(() => ({ query: new URLSearchParams(), open: vi.fn(), close: vi.fn(), back: vi.fn(), tabTitle: vi.fn() }));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../shell/workspace", async (original) => ({ ...await original(),
  usePaneQuery: () => [workspace.query, vi.fn()],
  useTabTitle: workspace.tabTitle,
  useWorkspace: () => ({ tab: "tab-1", isActive: true, open: workspace.open, close: workspace.close, back: workspace.back, setTitle: vi.fn() }),
}));
vi.mock("../../sources/corpus/corpusSelectionContext", () => ({ useCorpusSelection: () => ({ selectedCorpus: null }) }));
vi.mock("../../../api/content/workflowsApi", () => ({
  listContentVersions: vi.fn().mockResolvedValue([{ commit: "model", committedAt: "2026-10-21T12:00:00Z", message: "Model" }]),
  listWorkflows: vi.fn().mockResolvedValue({ version: "project@model", workflows: [{ reference: "wf@1", name: "Fictional Workflow", description: "", stepCount: 2, readsSourceVersion: false, runsInProject: true, abstract: false, lifecycle: { state: "active" as const, reason: null, replacedBy: null }, startsNewWork: true, inputs: [], purpose: null, library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "" }] }),
  listWorkflowsGiving: vi.fn().mockResolvedValue(new Set()),
  openProjectContent: vi.fn(),
}));
vi.mock("../../../api/threads/threadsApi", async () => ({
  newClientKey: () => "fresh-key",
  listThreads: vi.fn().mockResolvedValue([]),
  listRecentWorkflows: vi.fn().mockResolvedValue([]),
  readThread: vi.fn(),
  startThread: vi.fn().mockResolvedValue({ threadId: "thread-1" }),
  listStartWorkflows: vi.fn().mockResolvedValue(new Set(["wf@1"])),
  postMessage: vi.fn().mockResolvedValue({}),
  requestTurn: vi.fn().mockResolvedValue({ number: 2 }),
  answerHumanStep: vi.fn().mockResolvedValue({}),
  prepareStart: vi.fn().mockResolvedValue((await import("./preparedFixtures")).preparedWorkflow("edit")),
  forkThread: vi.fn(),
}));
// The server allows each start these fictional Workflows ask for.
vi.mock("../../../api/threads/startDecisionApi", async (original) => {
  const { ALLOWED } = await import("../../../api/access/decisionFixtures");
  return { ...await original<object>(), readStartDecision: () => Promise.resolve(ALLOWED) };
});
// Nothing holds the fictional project's Runs.
vi.mock("../../../api/threads/startHoldApi", () => ({ readStartHold: () => Promise.resolve(null) }));
// Every item kind has its served class here, so the preparation asks which Workflows make it.
vi.mock("../../../api/content/processTermWords", async (original) => ({ ...await original(), requireProcessTerms: () => Promise.resolve(), itemKindClass: () => "https://w3id.org/hisqu/dmw/process#Item" }));
vi.mock("../data/threadListEvents", () => ({ notifyThreadListChanged: vi.fn(), onThreadListChanged: () => () => undefined }));
vi.mock("../../changeSets/changeSetChoice", () => ({ commitToChangeSet: vi.fn().mockResolvedValue({ kind: "proposed", changeSetId: "cs-1" }) }));
vi.mock("../../../api/content/changeSetsApi", () => ({ readChangeSetHead: vi.fn().mockResolvedValue("head-1") }));
// The item's form saves through the step around it, as AddToChangeSet does.
vi.mock("../page/currentStep/EditedItemEditor", () => ({
  default: function SavingEditor() {
    const step = useContext(ChangeSetStepContext);
    return createElement("button", { type: "button", onClick: () => { void step.save("fictional-project", { kind: "new", title: "Edit" }, []); } }, "save the form");
  },
}));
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
    root.render(withWorkspace(createElement(MemoryRouter, null, inChosenProject(createElement(ThreadPreparationPage), "fictional-project", allowing(["make_release", "propose_change"], "fictional-project")))));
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
    workflows: [{ reference: "wf@1", name: "Fictional Workflow", description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, abstract: false, lifecycle: { state: "active" as const, reason: null, replacedBy: null }, startsNewWork: true, inputs: [], purpose: null, library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "" }],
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

// Spec: F37 and ADR-0031 D3, asking the agent about an item starts the Run of the Workflow whose proposal step gives
// the change set to review ("Improve this process", purpose `change_process`); the prepared message waits as the
// answer to its first person step. No free Run: its reply turn proposes nothing (the 25 Nov audit's finding 1).
it("asks the agent in the process change Workflow: its first step's answer waits prepared, nothing goes to a chat", async () => {
  const listing = { version: "project@model", workflows: [{ reference: "improve@1", name: "Improve this process", description: "", stepCount: 5, readsSourceVersion: false, runsInProject: true, abstract: false, lifecycle: { state: "active" as const, reason: null, replacedBy: null }, startsNewWork: true, inputs: [], purpose: "change_process" as const, library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "" }] };
  vi.mocked(listWorkflows).mockResolvedValueOnce(listing);
  vi.mocked(listWorkflowsGiving).mockResolvedValueOnce(new Set(["improve@1"]));
  await show({ kind: "edit", projectId: "fictional-project", returnTo: "/items/step-1@a", itemKind: "step", item: "step-1@a", name: "Annotate" });
  await act(async () => {
    button("threads.prepare.author.startAgent").click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ workflow: "improve@1", clientRequestId: "request-1" }));
  expect(postMessage).not.toHaveBeenCalled();
  expect(readPreparedAnswer("thread-1")).toBe("authoring.ask.aboutItem");
  expect(workspace.open).toHaveBeenCalledExactlyOnceWith("/threads/thread-1");
});

it("gives the title owner its preparation heading and item name separately (F116, T-S1)", async () => {
  // Spec: T-S1 assigns title composition to the workspace; the page supplies its content facts.
  await show({ kind: "edit", projectId: "fictional-project", returnTo: "/items/step-1@a", itemKind: "step", item: "step-1@a", name: "Annotate" });
  expect(workspace.tabTitle).toHaveBeenLastCalledWith({ kind: "preparation", heading: "threads.prepare.titles.edit", name: "Annotate" });
  await show({ kind: "run", projectId: "fictional-project", returnTo: null, workflow: null, entries: [], corpusVersion: null }, "request-2");
  expect(workspace.tabTitle).toHaveBeenLastCalledWith({ kind: "preparation", heading: "threads.prepare.titles.run", name: "" });
});

it("closing beside the context closes its tab and starts nothing", async () => {
  await show({ kind: "run", projectId: "fictional-project", returnTo: "/documents/letter-1@v1", workflow: null, entries: [], corpusVersion: null });
  await act(async () => { button("common.cancel").click(); await Promise.resolve(); });
  expect(workspace.close).toHaveBeenCalledOnce();
  expect(startThread).not.toHaveBeenCalled();
});

it("cancelling a new Thread steps back, as /threads itself is the draft and would open another (F108, Sol r1 S1)", async () => {
  await show({ kind: "run", projectId: "fictional-project", returnTo: null, workflow: null, entries: [], corpusVersion: null });
  await act(async () => { button("common.cancel").click(); await Promise.resolve(); });
  expect(workspace.back).toHaveBeenCalledWith("/documents");
  expect(workspace.open).not.toHaveBeenCalledWith("/threads");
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

const EDIT_LISTING = {
  version: "project@model",
  workflows: [{ reference: "edit@1", name: "Edit an item", description: "", stepCount: 3, readsSourceVersion: false, runsInProject: true, abstract: false, lifecycle: { state: "active" as const, reason: null, replacedBy: null }, startsNewWork: true, inputs: [], purpose: "edit_item" as const, library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "" }],
};

it("edits by hand in the \"Edit an item\" step's view: opening it starts nothing, its save starts the Thread and answers the step (ADR-0031 D2, WA-11)", async () => {
  // The preparation's listing, then the save's own.
  vi.mocked(listWorkflows).mockResolvedValueOnce(EDIT_LISTING).mockResolvedValueOnce(EDIT_LISTING);
  vi.mocked(startThread).mockResolvedValueOnce({ threadId: "thread-2", projection: { open_human_step: null }, detail: { steps: [{ step_key: "edit", progress: "due", display_state: "ready" }, { step_key: "review", progress: "due", display_state: "ready" }] } } as never);
  await show({ kind: "edit", projectId: "fictional-project", returnTo: "/items/step-1@a", itemKind: "step", item: "step-1@a", name: "Annotate" });
  // A shipped single-job Workflow is no general choice; "by hand" is its step.
  expect([...container.querySelectorAll("label")].some((label) => label.textContent.includes("Edit an item"))).toBe(false);
  await act(async () => {
    [...container.querySelectorAll("label")].find((label) => label.textContent.includes("threads.prepare.author.byHand"))?.click();
    await Promise.resolve();
  });
  expect(startThread).not.toHaveBeenCalled();
  await act(async () => {
    button("save the form").click();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ workflow: "edit@1", clientRequestId: "request-1" }));
  expect(requestTurn).toHaveBeenCalledExactlyOnceWith("thread-2", expect.objectContaining({ stepKey: "edit", inputValues: { item: "step-1@a" } }));
  expect(answerHumanStep).toHaveBeenCalledExactlyOnceWith("thread-2", expect.objectContaining({ answersEntry: 2, result: expect.objectContaining({ change_set_id: "cs-1", head: "head-1" }) as unknown, clientRequestId: "request-1-answer" }));
  expect(workspace.open).toHaveBeenCalledExactlyOnceWith("/threads/thread-2");
});

it("opens an old form address's preparation on the manual way, so the step's view shows at once (CP-06)", async () => {
  vi.mocked(listWorkflows).mockResolvedValueOnce(EDIT_LISTING);
  await show({ kind: "edit", projectId: "fictional-project", returnTo: null, itemKind: "step", item: "step-1@a", name: "Annotate", way: "by_hand" });
  expect(button("save the form")).toBeTruthy();
  expect(startThread).not.toHaveBeenCalled();
});


it("offers no bare form for an edit by hand when \"Edit an item\" is not listed (ADR-0037 D6, E-1)", async () => {
  vi.mocked(listWorkflows).mockResolvedValueOnce({ version: "project@model", workflows: [] });
  await show({ kind: "edit", projectId: "fictional-project", returnTo: "/items/step-1@a", itemKind: "step", item: "step-1@a", name: "Annotate" });
  expect([...container.querySelectorAll("label")].some((label) => label.textContent.includes("threads.prepare.author.byHand"))).toBe(false);
  expect(workspace.open).not.toHaveBeenCalled();
});
