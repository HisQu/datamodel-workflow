// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import { processTerm } from "../../../api/content/processTerms";
import WorkflowLibrary from "./WorkflowLibrary";

const workflow = (id: string, facts: Partial<WorkflowSummary> = {}): WorkflowSummary => ({
  reference: `${id}@1`, name: `Fictional ${id}`, description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, inputs: [], outputTypes: [], purpose: null,
  library: null, fromBasis: false, partOf: [], kindClass: processTerm("Workflow"), kindOf: null, ...facts,
});
const LISTED = [
  workflow("modelling", { fromBasis: true }),
  workflow("prepare", { fromBasis: true, partOf: [{ reference: "modelling@1", name: "Fictional modelling" }] }),
  workflow("own"),
  workflow("guideline", { fromBasis: true }),
];
/** The person's starred Workflows, by item ID. */
let starred = new Set(["guideline"]);
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../api/content/workflowsApi", () => ({ listWorkflows: () => Promise.resolve({ version: "fictional", workflows: LISTED }) }));
vi.mock("../../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../../api/userPreferencesApi");
  return {
    useUserPreferences: () => ({ status: "loaded", saving: false, preferences: { ...DEFAULT_USER_PREFERENCES, favouriteWorkflows: starred } }),
    changePreferences: vi.fn(),
  };
});

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  starred = new Set(["guideline"]);
});

/** The sidebar as the shell mounts it: under a router with no routes of its own, at `address`. */
async function renderAt(address: string) {
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: [address] }, createElement(WorkflowLibrary, { projectId: "fictional-project" })));
    await Promise.resolve();
  });
}
afterEach(() => { act(() => { root.unmount(); }); container.remove(); });

// Spec: F111 (F97): the Workflows sidebar is grouped as the Thread view's chooser is, with the same
// favourites, groups and folded parts, and a star on each Workflow; one list, not a second, flat one.
it("groups the sidebar's Workflows as every Workflow list, each with its star", async () => {
  await renderAt("/workflows");
  const headings = [...container.querySelectorAll("h4, summary")].map((heading) => heading.textContent);
  expect(headings).toEqual(["workflows.list.groups.favourites", "workflows.list.groups.project", "workflows.list.groups.basis", "workflows.list.groups.parts"]);
  expect(container.querySelector("details")?.textContent).toContain("Fictional prepare");
  const stars = [...container.querySelectorAll<HTMLButtonElement>("button[aria-pressed]")];
  expect(stars.map((star) => star.getAttribute("aria-pressed"))).toEqual(["true", "false", "false", "false"]);
  // A star is a button beside the Workflow's link, never inside it.
  expect(container.querySelector("a button")).toBeNull();
});

// Spec: Sol S1: the open Workflow is read from the address, so its row is marked and a folded group holding it opens.
it("marks the open Workflow and opens the folded group that holds it", async () => {
  await renderAt("/workflows/prepare@1");
  expect(container.querySelector("details")?.open).toBe(true);
  expect(container.querySelector('a[aria-current="page"]')?.textContent).toContain("Fictional prepare");
});

// Spec: Sol S3: a starred part still says what it is part of, in the sidebar as in the chooser.
it("says a starred part is one", async () => {
  starred = new Set(["prepare"]);
  await renderAt("/workflows");
  const favourites = container.querySelector('section[aria-label="workflows.list.groups.favourites"]');
  expect(favourites?.textContent).toContain("Fictional prepare");
  expect(favourites?.textContent).toContain("workflows.list.partOf");
});
