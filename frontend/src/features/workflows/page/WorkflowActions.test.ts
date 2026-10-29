// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import WorkflowActions from "./WorkflowActions";

const dialogs = vi.hoisted(() => ({
  prepare: vi.fn(),
}));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../threads/prepare", async (original) => ({ ...await original<object>(), useThreadPreparation: () => ({ prepare: dialogs.prepare }) }));

const REFERENCE = "01a15806-0000-7000-8000-000000000001@b02d5cd6a6548a048db75c2bf57e130ceaa6f9ff";
let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  container = document.createElement("div");
  root = createRoot(container);
  await act(async () => {
    await Promise.resolve();
    root.render(createElement(WorkflowActions, { projectId: "fictional-project", reference: REFERENCE, name: "Fictional Workflow" }));
  });
});

afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  vi.unstubAllGlobals();
});

function button(label: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) {
    throw new Error(`no button ${label}`);
  }
  return found;
}

it("puts running first, then the two ways of editing (F116)", () => {
  expect([...container.querySelectorAll("button")].map((candidate) => candidate.textContent)).toEqual(["workflows.view.run", "workflows.edit.open", "workflows.edit.inThread"]);
});

it("runs the Workflow by preparing a run of this exact version, beside this page, with no document", async () => {
  await act(async () => { button("workflows.view.run").click(); await Promise.resolve(); });
  expect(dialogs.prepare).toHaveBeenCalledExactlyOnceWith({
    kind: "run",
    projectId: "fictional-project",
    returnTo: `/workflows/${REFERENCE}`,
    workflow: REFERENCE,
    entries: [],
    corpusVersion: null,
  });
});

// Spec: F116 "Bearbeiten …", F51: the editor fills the Thread view; its Save runs the edit step (ADR-0031 D2).
it("edits by preparing this Workflow version's edit by hand, the editor in the Thread view, never a modal", async () => {
  await act(async () => { button("workflows.edit.open").click(); await Promise.resolve(); });
  expect(dialogs.prepare).toHaveBeenCalledExactlyOnceWith({
    kind: "edit",
    projectId: "fictional-project",
    returnTo: `/workflows/${REFERENCE}`,
    itemKind: "workflow",
    item: REFERENCE,
    name: "Fictional Workflow",
    way: "by_hand",
  });
});

it("edits in a Thread by preparing the agent's Thread on this Workflow version (F116)", async () => {
  await act(async () => { button("workflows.edit.inThread").click(); await Promise.resolve(); });
  expect(dialogs.prepare).toHaveBeenCalledExactlyOnceWith({
    kind: "edit",
    projectId: "fictional-project",
    returnTo: `/workflows/${REFERENCE}`,
    itemKind: "workflow",
    item: REFERENCE,
    name: "Fictional Workflow",
    way: "with_the_agent",
  });
});
