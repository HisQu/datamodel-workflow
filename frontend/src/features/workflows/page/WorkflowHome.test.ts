// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { WorkflowSummary } from "../../../api/content/workflowsApi";
import { listedWorkflow } from "../list/workflowListFixtures";
import WorkflowHome from "./WorkflowHome";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, values?: Record<string, unknown>) => (values === undefined ? key : `${key} ${JSON.stringify(values)}`) }) }));
/** The person's projects by ID: the one open here and a library it pins. */
const PROJECT_NAMES = vi.hoisted((): Readonly<Record<string, string>> => ({ "fictional-project": "Fictional Charters", "fictional-library": "Fictional Glossary Library" }));
vi.mock("../../../projects/projectContext", () => ({ useProjectName: (projectId: string) => PROJECT_NAMES[projectId] }));
/** The project's Workflow listing at its latest model version, as the server gives it. */
const listing = vi.hoisted(() => ({ workflows: [] as WorkflowSummary[] }));
vi.mock("../../../api/content/workflowsApi", () => ({ listWorkflows: () => Promise.resolve({ version: "content@1", workflows: listing.workflows }) }));
vi.mock("../../versions", () => ({
  useVersionLabels: () => ({ status: "loaded", value: new Map() }),
  labelOf: () => ({ version: "1.2.0", changeLine: "" }),
}));
vi.mock("../../items", async (original) => ({
  ...await original(),
  ItemReferenceName: ({ reference }: { reference: string }) => createElement("a", { "data-derived-from": reference }),
}));

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(() => { act(() => { root.unmount(); }); vi.unstubAllGlobals(); });

/** The page's home line for the version `extract@7` of the listed Workflow `extract`. */
async function showHome(listed: Partial<WorkflowSummary>, derivedFrom: readonly string[] = []) {
  listing.workflows = [listedWorkflow("other"), listedWorkflow("extract", listed)];
  await act(async () => {
    root.render(createElement(WorkflowHome, { projectId: "fictional-project", reference: "extract@7", derivedFrom }));
    await Promise.resolve();
  });
  return container.querySelector("[data-workflow-home]")?.textContent ?? "";
}

// Spec: Johannes, 1 Dec 08:41 ("I can't grasp from this view which projet this schema belongs to"), F63: a process
// schema's own page says where it lives, in the words and mark the lists use, and which version it is.
it("names the project for the project's own schema, with its version", async () => {
  const home = await showHome({});
  expect(home).toContain("workflows.list.groups.project");
  expect(home).toContain("Fictional Charters");
  expect(home).toContain('authoring.item.version {"version":"1.2.0"}');
  expect(home).not.toContain("workflows.list.groups.basis");
});

it("says a schema of the DMW basis comes from the DMW basis, not from the project", async () => {
  const home = await showHome({ fromBasis: true, library: "fictional-basis" });
  expect(home).toContain("workflows.list.groups.basis");
  expect(home).not.toContain("workflows.list.groups.project");
  expect(home).not.toContain("Fictional Charters");
});

it("names a pinned library by its project's name", async () => {
  const home = await showHome({ library: "fictional-library" });
  expect(home).toContain('workflows.edit.picker.library {"name":"Fictional Glossary Library"}');
  expect(home).not.toContain("workflows.list.groups.project");
});

// Spec: P-16: a derived schema links the exact version it was derived from.
it("links the version a derived schema was derived from", async () => {
  const home = await showHome({}, ["source@3"]);
  expect(home).toContain("authoring.item.derivedFrom");
  expect(container.querySelector("[data-derived-from]")?.getAttribute("data-derived-from")).toBe("source@3");
});
