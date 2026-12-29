// @vitest-environment happy-dom
import { withWorkspace } from "../../../../shell/workspace/workspaceTestFixture";
import i18n from "i18next";
import { act, createElement, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import AddToChangeSet from "../../../processAuthoring/draft/AddToChangeSet";
import UnsavedDraftGuard from "../../../processAuthoring/draft/UnsavedDraftGuard";
import { useUnsavedDraft } from "../../../processAuthoring/draft/useUnsavedDraft";
import { requireProcessTerms } from "../../../../api/content/processTermWords";
import { processTerm } from "../../../../api/content/processTerms";
import { listWorkflows, listWorkflowsGiving } from "../../../../api/content/workflowsApi";
import { startThread } from "../../../../api/threads/threadsApi";
import { UiErrorException } from "../../../../errors/uiError";
import { listedWorkflow } from "../../../workflows/list/workflowListFixtures";
import type { AuthorIntent, EditIntent } from "../threadIntent";
import AuthorPreparation from "./AuthorPreparation";
import type { ProjectContextValue } from "../../../../projects/projectContext";
import { chosenProject, inChosenProject, inProjects } from "../../../../projects/projectContextFixture";

/** The tab's project, where the person may propose changes: a Thread can start. */
const MAY_PROPOSE = new Map([["propose_change", { refusal: null, concern: null, remedy: null, projectId: "fictional-project" }]] as const);

const { opened } = vi.hoisted(() => ({ opened: vi.fn() }));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../../shell/workspace", async (original) => ({ ...await original(), useWorkspace: () => ({ open: opened }) }));
vi.mock("../../../changeSets/ChangeSetPicker", () => ({ default: () => null }));
vi.mock("../../../changeSets/changeSetChoice", () => ({ commitToChangeSet: vi.fn().mockResolvedValue({ kind: "proposed", changeSetId: "cs-1" }) }));
// The change set "cs-1" is in review in another Run.
vi.mock("../../../../api/content/reviewsApi", async (original) => ({
  ...await original(),
  getReview: () => Promise.resolve({ reviewSubject: { threadId: "another-run", stepKey: "review" } }),
}));
vi.mock("../../../../api/content/changeSetsApi", () => ({ readChangeSetHead: vi.fn().mockResolvedValue("head-1") }));
vi.mock("../../../../api/content/workflowsApi", () => ({
  listWorkflows: vi.fn().mockResolvedValue({
    version: "project@model",
    workflows: [
      { reference: "edit@1", name: "Edit an item", description: "", stepCount: 3, readsSourceVersion: false, runsInProject: true, abstract: false, inputs: [], purpose: "edit_item", library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "" },
      { reference: "improve@1", name: "Improve this process", description: "", stepCount: 5, readsSourceVersion: false, runsInProject: true, abstract: false, inputs: [], purpose: "change_process", library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "" },
    ],
  }),
  // "Improve this process" proposes every kind these tests make, as its proposal step declares.
  listWorkflowsGiving: vi.fn().mockResolvedValue(new Set(["improve@1"])),
}));
// The served classes of the kinds (`GET /content/process-terms`).
vi.mock("../../../../api/content/processTermWords", async (original) => {
  const { processTerm } = await import("../../../../api/content/processTerms");
  return { ...await original(), requireProcessTerms: vi.fn().mockResolvedValue(undefined), itemKindClass: (kind: string) => processTerm(kind === "prompt" ? "Prompt" : "Item") };
});
vi.mock("../../../../api/threads/threadsApi", async () => ({
  newClientKey: () => "fresh-key",
  startThread: vi.fn().mockResolvedValue({ threadId: "thread-2", projection: { open_human_step: { request_entry: 2, step_key: "edit" } }, detail: { steps: [{ step_key: "edit", progress: "due", display_state: "ready" }] } }),
  requestTurn: vi.fn().mockResolvedValue({ number: 2 }),
  answerHumanStep: vi.fn().mockResolvedValue({}),
  postMessage: vi.fn(),
  forkThread: vi.fn(),
  prepareStart: vi.fn().mockResolvedValue((await import("../preparedFixtures")).preparedWorkflow("edit")),
}));
vi.mock("../../data/threadListEvents", () => ({ notifyThreadListChanged: vi.fn() }));
// A form as the item forms are: a draft the guard watches, saved by AddToChangeSet, which marks it saved after the save.
vi.mock("../../page/currentStep/EditedItemEditor", () => ({
  default: function DraftForm() {
    const [text, setText] = useState("Before");
    const { connectSaver, markSaved } = useUnsavedDraft(text);
    return createElement("div", null,
      createElement("button", { type: "button", onClick: () => { setText("After"); } }, "type"),
      createElement(AddToChangeSet, { ref: connectSaver, projectId: "fictional-project", defaultTitle: "Edit", commits: () => [], blockedBy: null, onSaved: markSaved }));
  },
}));

// What every new item's form reads first, and the server's check of its draft.
vi.mock("../../../processAuthoring/draft/authoringOptions", async (original) => ({
  ...await original(),
  useAuthoringOptions: () => ({
    state: { status: "loaded", value: { projectId: "fictional-project", items: [], catalogue: { status: "loading" } } },
    reload: vi.fn(),
  }),
}));
vi.mock("../../../processAuthoring/draft/useDefinitionCheck", async (original) => ({
  ...await original(),
  useDefinitionCheck: () => ({ status: "checking" }),
}));
vi.mock("../../../processAuthoring/similar/SimilarItemsPanel", () => ({ default: () => null }));

const button = (container: HTMLElement, label: string) => {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) throw new Error(`no button ${label}`);
  return found;
};

// ADR-0026 D3: a change set has one review, so an edit saved into one in review joins it: no Run starts, and the review's
// own address opens, which knows whether this person reads the Run it is in.
it.each([
  ["its new Run", {}, 1, "/threads/thread-2"],
  ["the review it was saved into", { into: "cs-1" }, 0, "/reviews/cs-1"],
])("opens %s after a save by hand, past the saved form's draft guard (Sol S1)", async (_to, chosen, starts, path) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(startThread).mockClear();
  opened.mockReset().mockImplementation((to: string) => router.navigate(to));
  const intent = { kind: "edit", projectId: "fictional-project", returnTo: null, itemKind: "artifact", item: "artifact-1@a", name: "Fictional artifact", way: "by_hand", ...chosen } as const;
  const router = createMemoryRouter([
    { path: "/prepare", element: createElement(UnsavedDraftGuard, null, createElement(AuthorPreparation, { intent, requestKey: "request-1", onStarted: (threadId: string) => { void router.navigate(`/threads/${threadId}`); } })) },
    { path: "*", element: createElement("p", null, "opened") },
  ], { initialEntries: ["/prepare"] });
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(inChosenProject(withWorkspace(createElement(RouterProvider, { router }), router), "fictional-project", MAY_PROPOSE)); await new Promise((resolve) => setTimeout(resolve, 0)); });
    await act(async () => { button(container, "type").click(); await Promise.resolve(); });
    await act(async () => { button(container, "authoring.changeSet.add").click(); await new Promise((resolve) => setTimeout(resolve, 0)); });
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(router.state.location.pathname).toBe(path);
    expect(container.textContent).toContain("opened");
    expect(startThread).toHaveBeenCalledTimes(starts);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});

it("asks the draft guard before another way closes the manual editor with unsaved changes (Sol R3-1)", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const intent = { kind: "edit", projectId: "fictional-project", returnTo: null, itemKind: "artifact", item: "artifact-1@a", name: "Fictional artifact" } as const;
  const router = createMemoryRouter([
    { path: "/prepare", element: createElement(UnsavedDraftGuard, null, createElement(AuthorPreparation, { intent, requestKey: "request-2", onStarted: () => undefined })) },
  ], { initialEntries: ["/prepare"] });
  const container = document.createElement("div");
  const root = createRoot(container);
  const way = (key: string) => [...container.querySelectorAll("label")].find((label) => label.textContent.includes(key));
  const agentWay = () => way("threads.prepare.author.agent");
  try {
    await act(async () => { root.render(inChosenProject(withWorkspace(createElement(RouterProvider, { router }), router), "fictional-project", MAY_PROPOSE)); await new Promise((resolve) => setTimeout(resolve, 0)); });
    await act(async () => { way("threads.prepare.author.byHand")?.click(); await Promise.resolve(); });
    await act(async () => { button(container, "type").click(); await Promise.resolve(); });
    await act(async () => { agentWay()?.click(); await Promise.resolve(); });
    // The editor stays, its change kept, until the person drops it.
    expect(document.body.textContent).toContain("authoring.unsaved.title");
    expect(button(container, "type")).toBeTruthy();
    await act(async () => { button(document.body, "authoring.unsaved.drop").click(); await Promise.resolve(); });
    expect([...container.querySelectorAll("button")].some((candidate) => candidate.textContent === "type")).toBe(false);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});

// Spec: F116 "Bearbeiten …": the Thread view is the item's editor; no choice of how, no list of Workflows, comes first.
it("shows only the editor for an edit asked for by hand", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const intent = { kind: "edit", projectId: "fictional-project", returnTo: null, itemKind: "workflow", item: "workflow-1@a", name: "Fictional Workflow", way: "by_hand" } as const;
  const router = createMemoryRouter([
    { path: "/prepare", element: createElement(UnsavedDraftGuard, null, createElement(AuthorPreparation, { intent, requestKey: "request-3", onStarted: () => undefined })) },
  ], { initialEntries: ["/prepare"] });
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(inChosenProject(withWorkspace(createElement(RouterProvider, { router }), router), "fictional-project", MAY_PROPOSE)); await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(button(container, "type")).toBeTruthy();
    expect(container.textContent).not.toContain("threads.prepare.author.how");
    expect(container.textContent).not.toContain("threads.prepare.author.agent");
    expect(container.textContent).not.toContain("threads.prepare.author.message");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});

// Spec: F116 "Bearbeiten im Thread" (interim until the fitting steps are served): the agent's Thread on the item, no choice of how, no list of Workflows.
it("offers only the message to the agent for an edit asked for in a Thread", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const intent = { kind: "edit", projectId: "fictional-project", returnTo: null, itemKind: "workflow", item: "workflow-1@a", name: "Fictional Workflow", way: "with_the_agent" } as const;
  const router = createMemoryRouter([
    { path: "/prepare", element: createElement(UnsavedDraftGuard, null, createElement(AuthorPreparation, { intent, requestKey: "request-4", onStarted: () => undefined })) },
  ], { initialEntries: ["/prepare"] });
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(inChosenProject(withWorkspace(createElement(RouterProvider, { router }), router), "fictional-project", MAY_PROPOSE)); await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(container.textContent).not.toContain("threads.prepare.author.how");
    expect(container.textContent).not.toContain("threads.prepare.author.byHand");
    expect(container.querySelector("textarea")).not.toBeNull();
    expect(button(container, "threads.prepare.author.startAgent")).toBeTruthy();
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});

// Spec: F37 and the intent map, "New …" offers the Workflows that make that kind of item: those module B would start
// that give a prompt, not every Workflow without a purpose, such as one that releases knowledge data.
// A failed read of the kinds' classes is a failed load to retry, never "no Workflows" (SOT-03b, Sol round 4).
it("offers for a new prompt the Workflows module B would start that make one, after a retry of a failed read (SOT-03b)", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const listing = { version: "project@model", workflows: [listedWorkflow("Release the knowledge data"), listedWorkflow("Draft a prompt")] };
  vi.mocked(listWorkflows).mockResolvedValueOnce(listing).mockResolvedValueOnce(listing);
  vi.mocked(requireProcessTerms).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
  vi.mocked(listWorkflowsGiving).mockResolvedValueOnce(new Set(["Draft a prompt@1"]));
  const intent = { kind: "author", projectId: "fictional-project", returnTo: null, itemKind: "prompt", draft: null, name: "" } as const;
  const router = createMemoryRouter([
    { path: "/prepare", element: createElement(UnsavedDraftGuard, null, createElement(AuthorPreparation, { intent, requestKey: "request-5", onStarted: () => undefined })) },
  ], { initialEntries: ["/prepare"] });
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(inChosenProject(withWorkspace(createElement(RouterProvider, { router }), router), "fictional-project", MAY_PROPOSE)); await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(container.textContent).not.toContain("threads.prepare.author.how");
    await act(async () => { button(container, "errors.retry").click(); await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(container.textContent).toContain("Draft a prompt");
    expect(container.textContent).not.toContain("Release the knowledge data");
    expect(listWorkflowsGiving).toHaveBeenCalledWith("fictional-project", "project@model", processTerm("Prompt"), expect.anything());
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});

// Spec: audit E3, "A project lacking its edit Workflow gets an explicit recovery, not a dead end", within ADR-0031 D2
// (every edit is a step of a Run) and ADR-0037 D6 (no bare form outside a Thread): an edit by hand in a project whose
// pinned DMW basis has no "Edit an item" says why, shows no editor, and leaves the agent chosen with its message.
it("says why an edit by hand is missing and offers the agent where the project runs no \"Edit an item\" Workflow", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(listWorkflows).mockResolvedValueOnce({ version: "project@model", workflows: [listedWorkflow("improve", { purpose: "change_process" })] });
  const intent = { kind: "edit", projectId: "fictional-project", returnTo: null, itemKind: "tool", item: "tool-1@a", name: "Fictional tool", way: "by_hand" } as const;
  const router = createMemoryRouter([
    { path: "/prepare", element: createElement(UnsavedDraftGuard, null, createElement(AuthorPreparation, { intent, requestKey: "request-6", onStarted: () => undefined })) },
  ], { initialEntries: ["/prepare"] });
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(inChosenProject(withWorkspace(createElement(RouterProvider, { router }), router), "fictional-project", MAY_PROPOSE)); await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(container.textContent).toContain("threads.prepare.author.noEditWorkflow");
    expect([...container.querySelectorAll("button")].some((candidate) => candidate.textContent === "type")).toBe(false);
    expect(container.textContent).not.toContain("threads.prepare.author.byHand");
    expect(container.textContent).toContain("threads.prepare.author.message");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});

// Spec: F37 and ADR-0031 D3, the agent's way is a Workflow whose output is the item kind; a free Run's reply turn has no
// proposal tool, so it would answer in prose with nothing to review (the 25 Nov audit's finding 1). Where the project's
// DMW basis has no process change Workflow that proposes the kind, the agent is not offered: the view says why, with the
// basis update where one waits, and nothing can start as the agent.
it("offers no agent where no process change Workflow proposes the kind, and says why", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(listWorkflowsGiving).mockResolvedValueOnce(new Set());
  const intent = { kind: "edit", projectId: "fictional-project", returnTo: null, itemKind: "capability_overrides", item: "overrides-1@a", name: "Fictional overrides", way: "with_the_agent" } as const;
  const router = createMemoryRouter([
    { path: "/prepare", element: createElement(UnsavedDraftGuard, null, createElement(AuthorPreparation, { intent, requestKey: "request-7", onStarted: () => undefined })) },
  ], { initialEntries: ["/prepare"] });
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(inChosenProject(withWorkspace(createElement(RouterProvider, { router }), router), "fictional-project", MAY_PROPOSE)); await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(container.textContent).toContain("threads.prepare.author.noAgentWorkflow");
    expect([...container.querySelectorAll("label")].some((label) => label.textContent.includes("threads.prepare.author.agent"))).toBe(false);
    expect(button(container, "threads.prepare.author.startAgent").disabled).toBe(true);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});

/**
 * Spec: F37 and ADR-0031 D3: "New …" opens the Thread view, where the item is made by agent or by hand. By hand is the
 * item's form right there; where the agent can't propose the kind, it is the way chosen and the view says why (R-15,
 * T-14). An explicit ask for the agent stays one. Fictional data only.
 */
describe("a new item, by agent or by hand", () => {
  // The forms' code loads on first use, which a busy host makes slow: it is loaded before the clock of a test runs.
  beforeAll(async () => {
    await import("./NewItemByHand");
    await import("../../../processAuthoring/labelLists/LabelListForm");
  }, 60_000);
const NOT_ALLOWED = new Map([
  [
    "propose_change",
    {
      refusal: "missing_permission",
      concern: "viewer",
      remedy: { needs: "propose", holders: [], deciders: [], canRequest: false },
      projectId: "fictional-project",
    },
  ],
] as const);
const NEW_LIST: AuthorIntent = {
  kind: "author",
  projectId: "fictional-project",
  returnTo: "/workflows",
  itemKind: "label_list",
  draft: null,
  name: "",
};
const EDIT: EditIntent = {
  kind: "edit",
  projectId: "fictional-project",
  returnTo: null,
  itemKind: "label_list",
  item: "list-1@a",
  name: "Fictional labels",
};

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  opened.mockClear();
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

/** Shows the preparation; what it gives back shows it again where the projects' reading has changed. */
async function show(intent: AuthorIntent | EditIntent, agentProposes: boolean) {
  vi.mocked(listWorkflowsGiving).mockResolvedValue(new Set(agentProposes ? ["improve@1"] : []));
  const preparation = createElement(AuthorPreparation, { intent, requestKey: "request-1", onStarted: () => undefined });
  const router = createMemoryRouter(
    [{ path: "/prepare", element: createElement(UnsavedDraftGuard, null, preparation) }],
    { initialEntries: ["/prepare"] },
  );
  const page = withWorkspace(createElement(RouterProvider, { router }), router);
  const render = (projects: ProjectContextValue) =>
    act(async () => {
      root.render(inProjects(page, projects));
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
  await render(chosenProject("fictional-project", MAY_PROPOSE));
  return render;
}

/** The form shows once its already loaded code is handed over. */
const formLoaded = () =>
  vi.waitFor(async () => {
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(nameFields()).toHaveLength(2);
  });
/** A new language: every reading is made again. */
const readAgain = () =>
  act(async () => {
    i18n.emit("languageChanged", "de");
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
async function typeName(): Promise<void> {
  const name = nameFields()[0];
  if (name === undefined) throw new Error("no name field");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(name, "Fictional offices");
    name.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}
const shown = (text: string) => container.textContent.includes(text);
const way = (key: string) =>
  [...container.querySelectorAll("label")]
    .find((label) => label.textContent.includes(`threads.prepare.author.${key}`))
    ?.querySelector("input");
const nameFields = () => container.querySelectorAll<HTMLInputElement>("input[lang]");
const WHY = "threads.prepare.author.noAgentWorkflow";

it("shows a new item's form at once where the agent can't propose the kind, and says why", async () => {
  await show(NEW_LIST, false);
  await formLoaded();
  expect(way("byHand")?.checked).toBe(true);
  expect(shown("authoring.labelList.newTitle")).toBe(true);
  expect(nameFields()).toHaveLength(2);
  expect(shown(WHY)).toBe(true);
  expect(shown("threads.prepare.author.openForm")).toBe(false);
});

it("keeps the agent chosen where it can propose the kind, with the form one choice away", async () => {
  await show(NEW_LIST, true);
  expect(way("agent")?.checked).toBe(true);
  expect(nameFields()).toHaveLength(0);
  expect(shown(WHY)).toBe(false);
  await act(async () => {
    way("byHand")?.click();
    await Promise.resolve();
  });
  await formLoaded();
  expect(nameFields()).toHaveLength(2);
  expect(opened).not.toHaveBeenCalled();
});

it("asks before the agent's way closes a new item's form with something in it", async () => {
  await show(NEW_LIST, true);
  await act(async () => {
    way("byHand")?.click();
    await Promise.resolve();
  });
  await formLoaded();
  await typeName();
  await act(async () => {
    way("agent")?.click();
    await Promise.resolve();
  });
  expect(document.body.textContent).toContain("authoring.unsaved.title");
  expect(nameFields()[0]?.value).toBe("Fictional offices");
});

// Spec: AU-1's draft is the person's until saved or dropped: what the view reads again closes no form (review B1).
it("keeps a new item's open form while what it stands on is read again, whatever that reading says", async () => {
  const render = await show(NEW_LIST, false);
  await formLoaded();
  await typeName();
  vi.mocked(listWorkflowsGiving).mockResolvedValue(new Set(["improve@1"]));
  await readAgain();
  expect(way("agent")?.checked).toBe(false);
  expect(nameFields()[0]?.value).toBe("Fictional offices");
  vi.mocked(listWorkflows).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
  await readAgain();
  // The loader keeps the listing for a new language: nothing to retry stands over the form.
  expect(shown("errors.retry")).toBe(false);
  expect(nameFields()[0]?.value).toBe("Fictional offices");
  const failed = { status: "failed", error: { kind: "serverUnreachable" } } as const;
  await render({ ...chosenProject("fictional-project", MAY_PROPOSE), selectedProject: failed });
  expect(nameFields()[0]?.value).toBe("Fictional offices");
  // What the person may no longer see goes, the listing's Workflows and what was made from them.
  const refusal = { kind: "unexpectedResponse", status: 403, reason: "notProblemDetails" } as const;
  vi.mocked(listWorkflows).mockRejectedValueOnce(new UiErrorException(refusal));
  await render(chosenProject("fictional-project", MAY_PROPOSE));
  await readAgain();
  expect(nameFields()).toHaveLength(0);
});

// Spec: once the app learns that the person is refused, what they had goes (the loader's threat model), and a form that
// went opens again only where the project allows the work (review round 5).
it("takes an open form away when the project refuses, and opens none where the work is not allowed", async () => {
  const refusal = { kind: "unexpectedResponse", status: 403, reason: "notProblemDetails" } as const;
  const allowed = chosenProject("fictional-project", MAY_PROPOSE);
  const render = await show(NEW_LIST, false);
  await formLoaded();
  await typeName();
  await render({ ...allowed, selectedProject: { status: "failed", error: refusal } });
  expect(nameFields()).toHaveLength(0);
  await render(allowed);
  await formLoaded();
  expect(nameFields()[0]?.value).toBe("");
  vi.mocked(listWorkflows).mockRejectedValueOnce(new UiErrorException(refusal));
  await readAgain();
  expect(nameFields()).toHaveLength(0);
  await render(chosenProject("fictional-project", NOT_ALLOWED));
  await readAgain();
  expect(nameFields()).toHaveLength(0);
});

it("shows an edit's editor where the caller asked for no way and the agent can't propose the kind", async () => {
  await show(EDIT, false);
  expect(way("byHand")?.checked).toBe(true);
  expect(button(container, "type")).toBeTruthy();
  expect(shown(WHY)).toBe(true);
});

it("keeps a form's draft with the agent it was brought to, and by hand goes back to that form", async () => {
  const draft = { ...NEW_LIST, returnTo: "/workflows/new/label-list", draft: { name: "Fictional offices" } };
  await show(draft, false);
  expect(way("byHand")?.checked).toBe(false);
  expect(shown("threads.prepare.author.message")).toBe(true);
  await act(async () => {
    way("byHand")?.click();
    await Promise.resolve();
  });
  // Its form is where it came from: a second, empty one here would lose the draft.
  expect(nameFields()).toHaveLength(0);
  await act(async () => {
    [...container.querySelectorAll("button")]
      .find((button) => button.textContent === "threads.prepare.author.openForm")
      ?.click();
    await Promise.resolve();
  });
  expect(opened).toHaveBeenCalledWith("/workflows/new/label-list", { placement: "content" });
});
});
