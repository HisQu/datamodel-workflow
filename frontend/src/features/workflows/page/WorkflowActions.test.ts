// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AccessDecisions, AccessRefusal, Decision } from "../../../api/access/decisions";
import type { ProjectSummary } from "../../../api/projectsApi";
import { chosenProject, inProjects } from "../../../projects/projectContextFixture";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import WorkflowActions from "./WorkflowActions";

const dialogs = vi.hoisted((): { prepare: ReturnType<typeof vi.fn>; starting: { current: unknown } } => ({
  prepare: vi.fn(),
  /** The start route's decision on running this Workflow; `null`: not known yet. */
  starting: { current: null },
}));
// The key, and the action a refusal names, so a test sees which action the sentence is about.
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, values?: { action?: string }) => (values?.action === undefined ? key : `${key}(${values.action})`), i18n: { resolvedLanguage: "en" } }), Trans: ({ i18nKey }: { i18nKey: string }) => i18nKey }));
vi.mock("../../threads/prepare", async (original) => ({ ...await original<object>(), useThreadPreparation: () => ({ prepare: dialogs.prepare }), useEntryStartDecision: () => dialogs.starting.current }));

const REFERENCE = "01a15806-0000-7000-8000-000000000001@b02d5cd6a6548a048db75c2bf57e130ceaa6f9ff";
let container: HTMLDivElement;
let root: Root;

const ALLOWED: Decision<AccessRefusal> = { refusal: null, concern: null, remedy: null, projectId: "fictional-project" };
const READER: Decision<AccessRefusal> = { refusal: "missing_permission", concern: "viewer", remedy: { needs: "propose", holders: [], deciders: ["Fictional Curator"], canRequest: false }, projectId: "fictional-project" };
const MAY_NOT_RELEASE: Decision<AccessRefusal> = { ...READER, remedy: { needs: "release", holders: [], deciders: ["Fictional Curator"], canRequest: false } };

/** How often `text` shows in the actions. */
const count = (text: string): number => container.textContent.split(text).length - 1;
const OWN_PROJECT: ProjectSummary = { projectId: "fictional-own", name: "Fictional own project", installationOwned: false, basis: null };

/** The actions in the fictional project, where the person's decision on proposing a change is `proposing`, and on
 * starting this Workflow `starting`. */
async function show(proposing: Decision<AccessRefusal>, core = false, starting: Decision<AccessRefusal> = proposing): Promise<void> {
  dialogs.starting.current = starting;
  const decisions: AccessDecisions = new Map([["propose_change", proposing]]);
  const chosen = chosenProject("fictional-project", decisions);
  const loaded = chosen.selectedProject?.status === "loaded" ? chosen.selectedProject.value : null;
  const projects = core && loaded !== null
    ? { ...chosen, projects: { status: "loaded" as const, value: [OWN_PROJECT] }, selectedProject: { status: "loaded" as const, value: { ...loaded, project: { ...loaded.project, installationOwned: true } } } }
    : chosen;
  await act(async () => {
    await Promise.resolve();
    root.render(withWorkspace(createElement(MemoryRouter, null, inProjects(createElement(WorkflowActions, { projectId: "fictional-project", reference: REFERENCE, name: "Fictional Workflow" }), projects))));
  });
}

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  container = document.createElement("div");
  root = createRoot(container);
  await show(ALLOWED);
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

// Spec: IM-PROJECTS 24 Nov ("a control that cannot work where it stands is not offered there"), GS-8 and the image
// review of 25 Nov (E2-V1): a person who may neither start this Workflow nor propose changes, the server refusing both
// for the same permission (`_start_action`), reads one sentence naming both, never a Run that would be refused.
it("says once that running and editing need the permission the person lacks, offering neither (GS-8, E2-V1)", async () => {
  await show(READER);
  expect(container.querySelectorAll("button[aria-disabled]")).toHaveLength(0);
  expect([...container.querySelectorAll("button")].map((candidate) => candidate.textContent)).not.toContain("workflows.view.run");
  expect(count("refusals.blocked.needFor(workflows.view.runningOrEditing)")).toBe(1);
  expect(count("refusals.blocked.needFor")).toBe(1);
  expect(count("refusals.blocked.canAdd")).toBe(1);
});

// Spec: E2-V1 and Sol's round on de7371b62 (S5): a Run refused for another permission than the edits, such as releasing,
// says its own sentence, with no locked button whose hover covers the graph's toolbar.
it("says separately what running and editing each need where they lack different permissions (E2-V1)", async () => {
  await show(READER, false, MAY_NOT_RELEASE);
  expect(container.querySelectorAll("button")).toHaveLength(0);
  expect(count("refusals.blocked.needFor(workflows.view.running)")).toBe(1);
  expect(count("refusals.blocked.needFor(workflows.view.editing)")).toBe(1);
});

// Spec: ADR-0031 D5 ("Keep a memory" starts with reading) and E2-V1: Run stays where the server admits its start,
// and the edits the person may not make are one sentence in their place.
it("keeps Run where the start is admitted and says why the edits are not (E2-V1)", async () => {
  await show(READER, false, ALLOWED);
  expect([...container.querySelectorAll("button")].map((candidate) => candidate.textContent)).toEqual(["workflows.view.run"]);
  expect(count("refusals.blocked.needFor(workflows.view.editing)")).toBe(1);
  expect(count("refusals.blocked.needFor")).toBe(1);
});

// Spec: IM-PROJECTS (the DMW core is read-only for now; F107 addendum) and E1's core recovery: DMW's own project
// offers neither Run nor Edit there, and says it is read-only and where work goes.
it("offers nothing that writes in DMW's own project and says it is read-only", async () => {
  await show({ refusal: "dmw_core", concern: "state", remedy: null, projectId: "fictional-project" }, true);
  expect(container.querySelectorAll("button")).toHaveLength(0);
  expect(container.textContent).toContain("threads.start.coreReadOnly");
});
