// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { PreferencesStatus } from "../../profile/preferences/userPreferences";
import { notifyThreadListChanged } from "../../threads/data/threadListEvents";
import WorkflowGroupList from "./WorkflowGroupList";
import { listedWorkflow } from "./workflowListFixtures";

const LISTED = [
  listedWorkflow("modelling", { fromBasis: true }),
  listedWorkflow("prepare", { fromBasis: true, partOf: [{ reference: "modelling@1", name: "modelling" }] }),
  listedWorkflow("own"),
  listedWorkflow("guideline", { fromBasis: true }),
];
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
/** The person's settings: their starred Workflows by item ID, whether they are read, and whether a change is saving. */
const settings = vi.hoisted(() => ({ starred: new Set<string>(), status: "loaded" as PreferencesStatus, saving: false }));
vi.mock("../../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../../api/userPreferencesApi");
  return { useUserPreferences: () => ({ status: settings.status, saving: settings.saving, preferences: { ...DEFAULT_USER_PREFERENCES, favouriteWorkflows: settings.starred } }), changePreferences: vi.fn() };
});
/** The Workflows started most recently in the project, by item; module C answers only about those asked. */
const recent = vi.hoisted(() => ({ items: [] as string[] }));
vi.mock("../../../api/threads/threadsApi", () => ({
  listRecentWorkflows: (_project: string, among: readonly string[], limit: number) => Promise.resolve(recent.items.filter((item) => among.includes(item)).slice(0, limit)),
}));

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Object.assign(settings, { starred: new Set(["guideline"]), status: "loaded", saving: false });
  recent.items = [];
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => { act(() => { root.unmount(); }); container.remove(); });

/** The list with a plain row per Workflow that places its marks, as each caller's row does; `current`: the Workflow open or chosen. */
async function render(current: string | null = null) {
  await act(async () => {
    root.render(createElement(WorkflowGroupList, { projectId: "fictional-project", workflows: LISTED, current, row: (workflow, marks) => createElement("p", { key: workflow.reference, "data-workflow": workflow.name }, workflow.name, marks) }));
    await Promise.resolve();
  });
}
async function search(words: string) {
  const field = container.querySelector<HTMLInputElement>('input[type="search"]');
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, words);
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}
const headings = () => [...container.querySelectorAll("h4, summary")].map((heading) => heading.textContent);
const parts = () => container.querySelector("details");
const row = (name: string) => container.querySelector(`[data-workflow="${name}"]`);
const recentRows = () => [...container.querySelectorAll('section[aria-label="workflows.list.groups.recent"] [data-workflow]')].map((shown) => shown.getAttribute("data-workflow"));

// Spec: F97, RL-4: favourites, the project's, the DMW basis, then the parts of other Workflows folded away, one part alone named in its heading.
it("folds the parts away, naming the only one, and opens them for the Workflow open or chosen", async () => {
  await render();
  expect(headings()).toEqual(["workflows.list.groups.favourites", "workflows.list.groups.project", "workflows.list.groups.basis", "workflows.list.groups.parts · prepare"]);
  expect(parts()?.open).toBe(false);
  await render("prepare@1");
  expect(parts()?.open).toBe(true);
});

// Spec: F111 with F123: one search for every Workflow list; a match among the folded parts is shown, and no match says so.
it("searches the Workflows and opens the parts for a match", async () => {
  await render();
  await search("prepare");
  expect(parts()?.open).toBe(true);
  expect(row("own")).toBeNull();
  await search("nothing like this");
  expect(container.textContent).toContain("workflows.list.noMatch");
});

// Spec: F97: where no heading says where a Workflow comes from, its row does; Sol S3: a starred part still says it is one.
it("marks where a favourite or a part comes from, and what a starred part is part of", async () => {
  settings.starred = new Set(["prepare", "own"]);
  await render();
  expect(row("prepare")?.textContent).toContain("workflows.list.partOf");
  expect(row("prepare")?.textContent).toContain("workflows.list.groups.basis");
  expect(row("own")?.textContent).toContain("workflows.list.groups.project");
  expect(row("modelling")?.textContent).not.toContain("workflows.list.groups.basis");
});

// Spec: F97: a star on each Workflow, pressed for a favourite; Sol F97 S1: the stars wait until the settings are read and while a change saves.
it.each([
  { status: "loaded", saving: false, held: false },
  { status: "loading", saving: false, held: true },
  { status: "loaded", saving: true, held: true },
] as const)("stars each Workflow, pressed for a favourite; settings $status, saving $saving: held $held", async ({ status, saving, held }) => {
  Object.assign(settings, { status, saving });
  await render();
  const stars = [...container.querySelectorAll<HTMLButtonElement>("button[aria-pressed]")];
  expect(stars.map((star) => [star.getAttribute("aria-pressed"), star.disabled])).toEqual([["true", held], ["false", held], ["false", held], ["false", held]]);
});

// Spec: F123 (F97, F111): every list leads with the three Workflows started most recently in the project, after the favourites, never a
// starred one (Sol F123 grouping S4), and reads them again when the project's Threads change (Sol S3: a start in another tab).
it("leads with the recently started Workflows that aren't starred, after the favourites, and follows new starts", async () => {
  recent.items = ["guideline", "own", "modelling", "prepare"];
  await render();
  expect(headings().slice(0, 2)).toEqual(["workflows.list.groups.favourites", "workflows.list.groups.recent"]);
  expect(recentRows()).toEqual(["own", "modelling", "prepare"]);
  recent.items = ["prepare"];
  await act(async () => { notifyThreadListChanged(); await Promise.resolve(); await Promise.resolve(); });
  expect(recentRows()).toEqual(["prepare"]);
});
