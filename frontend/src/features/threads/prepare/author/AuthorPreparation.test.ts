// @vitest-environment happy-dom
import { withWorkspace } from "../../../../shell/workspace/workspaceTestFixture";
import { act, createElement, useState } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { expect, it, vi } from "vitest";
import AddToChangeSet from "../../../processAuthoring/draft/AddToChangeSet";
import UnsavedDraftGuard from "../../../processAuthoring/draft/UnsavedDraftGuard";
import { useUnsavedDraft } from "../../../processAuthoring/draft/useUnsavedDraft";
import { requireProcessTerms } from "../../../../api/content/processTermWords";
import { processTerm } from "../../../../api/content/processTerms";
import { listWorkflows, listWorkflowsGiving } from "../../../../api/content/workflowsApi";
import { UiErrorException } from "../../../../errors/uiError";
import { listedWorkflow } from "../../../workflows/list/workflowListFixtures";
import AuthorPreparation from "./AuthorPreparation";
import { inChosenProject } from "../../../../projects/projectContextFixture";

/** The tab's project, where the person may propose changes: a Thread can start. */
const MAY_PROPOSE = new Map([["propose_change", { refusal: null, concern: null, remedy: null, projectId: "fictional-project" }]] as const);

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../../shell/workspace", async (original) => ({ ...await original(), useWorkspace: () => ({ open: vi.fn() }) }));
vi.mock("../../../changeSets/ChangeSetPicker", () => ({ default: () => null }));
vi.mock("../../../changeSets/changeSetChoice", () => ({ commitToChangeSet: vi.fn().mockResolvedValue({ kind: "proposed", changeSetId: "cs-1" }) }));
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

const button = (container: HTMLElement, label: string) => {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) throw new Error(`no button ${label}`);
  return found;
};

it("opens the edit's Thread after a save by hand, past the draft guard of the form it saved (Sol S1, ADR-0031 D2)", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const intent = { kind: "edit", projectId: "fictional-project", returnTo: null, itemKind: "artifact", item: "artifact-1@a", name: "Fictional artifact", way: "by_hand" } as const;
  const router = createMemoryRouter([
    { path: "/prepare", element: createElement(UnsavedDraftGuard, null, createElement(AuthorPreparation, { intent, requestKey: "request-1", onStarted: (threadId: string) => { void router.navigate(`/threads/${threadId}`); } })) },
    { path: "/threads/:threadId", element: createElement("p", null, "the Run") },
  ], { initialEntries: ["/prepare"] });
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => { root.render(inChosenProject(withWorkspace(createElement(RouterProvider, { router }), router), "fictional-project", MAY_PROPOSE)); await new Promise((resolve) => setTimeout(resolve, 0)); });
    await act(async () => { button(container, "type").click(); await Promise.resolve(); });
    await act(async () => { button(container, "authoring.changeSet.add").click(); await new Promise((resolve) => setTimeout(resolve, 0)); });
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(router.state.location.pathname).toBe("/threads/thread-2");
    expect(container.textContent).toContain("the Run");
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
