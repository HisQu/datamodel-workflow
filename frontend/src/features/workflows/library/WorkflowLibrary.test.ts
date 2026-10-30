// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import { processTerm } from "../../../api/content/processTerms";
import { notifyThreadListChanged } from "../../threads/data/threadListEvents";
import WorkflowLibrary from "./WorkflowLibrary";

const workflow = (id: string, facts: Partial<WorkflowSummary> = {}): WorkflowSummary => ({
  reference: `${id}@1`, name: `Fictional ${id}`, description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, inputs: [], outputTypes: [], purpose: null,
  library: null, fromBasis: false, partOf: [], kindClass: processTerm("Workflow"), kindOf: null, theme: null, searchText: `Fictional ${id}`, ...facts,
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
/** The Workflows started most recently in the project, by item; module C answers only about those asked. */
const recent = vi.hoisted(() => ({ items: [] as string[], asked: [] as (readonly string[])[] }));
vi.mock("../../../api/threads/threadsApi", () => ({
  listRecentWorkflows: (_project: string, among: readonly string[], limit: number) => {
    recent.asked.push(among);
    return Promise.resolve(recent.items.filter((item) => among.includes(item)).slice(0, limit));
  },
}));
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
  recent.items = [];
  recent.asked = [];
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
  expect(headings).toEqual(["workflows.list.groups.favourites", "workflows.list.groups.project", "workflows.list.groups.basis", "workflows.list.groups.parts · Fictional prepare"]);
  expect(container.querySelector("details")?.textContent).toContain("Fictional prepare");
  const stars = [...container.querySelectorAll<HTMLButtonElement>("button[aria-pressed]")];
  expect(stars.map((star) => star.getAttribute("aria-pressed"))).toEqual(["true", "false", "false", "false"]);
  // A star is a button beside the Workflow's link, never inside it.
  expect(container.querySelector("a button")).toBeNull();
});

// Spec: RL-4: one folded part is discoverable by its name before searching or opening the group.
it("names the only part in its collapsed group", async () => {
  await renderAt("/workflows");
  const parts = container.querySelector("details");
  expect(parts?.open).toBe(false);
  expect(parts?.querySelector("summary")?.textContent).toContain("Fictional prepare");
});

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

async function search(words: string) {
  const field = container.querySelector<HTMLInputElement>('input[type="search"]');
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, words);
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

// Spec: F123 (F97, F111): every Workflow list leads with the Workflows started most recently in the project, after the
// favourites, and reads them again when the project's Threads change (Sol S3: a start in another tab).
it("leads with the recently started Workflows, after the favourites, and follows new starts", async () => {
  recent.items = ["own"];
  await renderAt("/workflows");
  const headings = () => [...container.querySelectorAll("h4, summary")].map((heading) => heading.textContent);
  const recentGroup = () => container.querySelector('section[aria-label="workflows.list.groups.recent"]')?.textContent ?? "";
  expect(headings().slice(0, 2)).toEqual(["workflows.list.groups.favourites", "workflows.list.groups.recent"]);
  expect(recentGroup()).toContain("Fictional own");
  recent.items = ["modelling", "own"];
  await act(async () => { notifyThreadListChanged(); await Promise.resolve(); await Promise.resolve(); });
  expect(recentGroup()).toContain("Fictional modelling");
});

// Spec: Sol F123 grouping S4: a starred Workflow stays among the favourites and never takes one of the three recent places.
it("fills the recent places with Workflows that aren't starred", async () => {
  recent.items = ["guideline", "own", "modelling", "prepare"];
  await renderAt("/workflows");
  expect(recent.asked.at(-1)).not.toContain("guideline");
  const recentGroup = container.querySelector('section[aria-label="workflows.list.groups.recent"]')?.textContent ?? "";
  expect(["Fictional own", "Fictional modelling", "Fictional prepare"].every((name) => recentGroup.includes(name))).toBe(true);
  expect(recentGroup).not.toContain("Fictional guideline");
});

// Spec: F111 with F123: one search for every Workflow list; a match among the folded parts is shown, and no match says so.
it("searches the Workflows and opens the parts for a match", async () => {
  await renderAt("/workflows");
  await search("prepare");
  expect(container.querySelector("details")?.open).toBe(true);
  expect(container.textContent).not.toContain("Fictional own");
  await search("nothing like this");
  expect(container.textContent).toContain("workflows.list.noMatch");
});
