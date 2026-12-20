// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listProjects, type ProjectSummary } from "../api/projectsApi";
import { UiErrorException } from "../errors/uiError";
import { readLastProject, rememberLastProject } from "./lastProject";
import ProjectProvider from "./ProjectProvider";

/**
 * Spec: IM-PROJECTS (24 Nov): DMW's own project is never where work opens on its own. A default saved in this
 * browser counts only once the projects list confirms it: one naming DMW's own project, or a project that is
 * gone, is dropped as if none was saved; while the list can't be read, the workspace gets none. Fictional data.
 */

vi.mock("../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../session/sessionContext", () => ({ useSession: () => ({ session: {} }) }));
vi.mock("../session/sessionMachine", async () => {
  const { ALLOWED } = await import("../api/access/decisionFixtures");
  return { sessionDecision: () => ALLOWED };
});

const CORE: ProjectSummary = { projectId: "dmw", name: "DMW", installationOwned: true, basis: null };
const WORKSHOP: ProjectSummary = {
  projectId: "workshop",
  name: "Fictional workshop",
  installationOwned: false,
  basis: null,
};

let root: Root;
const kept = vi.fn();
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  kept.mockClear();
  root = createRoot(document.createElement("div"));
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  rememberLastProject(null);
  vi.unstubAllGlobals();
});

async function startWith(saved: string) {
  rememberLastProject(saved);
  await act(async () => {
    root.render(createElement(ProjectProvider, { workedIn: null, onKept: kept, children: null }));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

it("drops a saved default that names DMW's own project", async () => {
  vi.mocked(listProjects).mockResolvedValue([CORE, WORKSHOP]);
  await startWith(CORE.projectId);
  expect(kept).not.toHaveBeenCalled();
  expect(readLastProject()).toBeNull();
});

it("drops a saved default that names a project that is gone", async () => {
  vi.mocked(listProjects).mockResolvedValue([CORE, WORKSHOP]);
  await startWith("deleted-project");
  expect(kept).not.toHaveBeenCalled();
  expect(readLastProject()).toBeNull();
});

it("gives the workspace a saved default the list confirms", async () => {
  vi.mocked(listProjects).mockResolvedValue([CORE, WORKSHOP]);
  await startWith(WORKSHOP.projectId);
  expect(kept).toHaveBeenCalledWith(WORKSHOP.projectId);
});

it("gives the workspace no default while the list can't be read, and keeps the saved one for later", async () => {
  vi.mocked(listProjects).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  await startWith(WORKSHOP.projectId);
  expect(kept).not.toHaveBeenCalled();
  expect(readLastProject()).toBe(WORKSHOP.projectId);
});
