// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import "../../i18n";
import ProjectlessPlacePage from "./ProjectlessPlacePage";

const opened = vi.hoisted(() => [] as unknown[][]);
vi.mock("./useWorkspace", () => ({ useWorkspace: () => ({ open: (...call: unknown[]) => { opened.push(call); } }) }));
const PROJECTS = [
  { projectId: "project-a", name: "Fictional letters", installationOwned: false, basis: null },
  { projectId: "project-b", name: "Fictional registers", installationOwned: false, basis: null },
];
vi.mock("../../projects/projectContext", () => ({ useProjects: () => ({ projects: { status: "loaded", value: PROJECTS }, mayChoose: () => true, reloadProjects: () => undefined }) }));
vi.mock("../../api/threads/threadsApi", () => ({ readThread: vi.fn(() => Promise.resolve({ projectId: "project-b" })) }));
vi.mock("../../api/content/sourcesApi", () => ({
  readSourceDocument: vi.fn(() => Promise.resolve({ corpusId: "corpus-of-b" })),
  findLatestDocumentVersion: vi.fn(() => Promise.resolve({ documentId: "doc-1", version: "v9" })),
}));
vi.mock("../../api/content/corporaApi", () => ({
  listCorpora: vi.fn((projectId: string) => Promise.resolve(projectId === "project-b" ? [{ corpusId: "corpus-of-b" }] : [{ corpusId: "corpus-of-a" }])),
}));

const PREPARATION = new URLSearchParams({ intent: JSON.stringify({ kind: "release", projectId: "project-b", returnTo: null }), request: "request-1" }).toString();

afterEach(() => { opened.length = 0; localStorage.clear(); });

async function show(path: string) {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: [path] }, createElement(ProjectlessPlacePage)));
    await Promise.resolve();
  });
  for (let round = 0; round < 5; round++) await act(async () => { await Promise.resolve(); });
  return { host, unmount: () => { act(() => { root.unmount(); }); vi.unstubAllGlobals(); } };
}

// Spec: Q-37; the 19 Nov review found a stored link opened under the reader's project, not the place's. An old
// address of a Run's entry, a document, a term and a section each open in the right project, replacing it.
it.each([
  ["a Run's entry, in the Run's project", "/threads/run-1#4", "project-a", "/p/project-b/threads/run-1#4"],
  ["a document, in the project whose corpus holds it", "/sources/doc-1@v2", "project-a", "/p/project-b/documents/doc-1@v2"],
  ["a term, in the project last worked in", "/data-model/v1/terms/t-1", "project-b", "/p/project-b/data-model/v1/terms/t-1"],
  ["a section, in the project last worked in", "/documents", "project-a", "/p/project-a/documents"],
  ["work in preparation, in its intent's project", `/threads/new?${PREPARATION}`, "project-a", `/p/project-b/threads/new?${PREPARATION}`],
])("opens %s", async (_kind, path, lastProject, expected) => {
  localStorage.setItem("dmw.selectedProject", lastProject);
  const page = await show(path);
  expect(opened).toEqual([[expected, { placement: "active", replace: true }]]);
  page.unmount();
});

// Spec: the orchestrator's answer of 19 Nov: a redirect never guesses between two projects; the chooser completes the address.
it("lets the person choose between two projects when nothing says which, and opens the place there", async () => {
  const page = await show("/workflows");
  expect(opened).toEqual([]);
  const choices = [...page.host.querySelectorAll("button")];
  expect(choices.map((button) => button.textContent)).toEqual(["Fictional letters", "Fictional registers"]);
  act(() => { choices[1]?.click(); });
  expect(opened).toEqual([["/p/project-b/workflows", { placement: "active", replace: true }]]);
  page.unmount();
});
