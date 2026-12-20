// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import { readProject } from "../api/projectsApi";
import { UiErrorException } from "../errors/uiError";
import { ProjectListContext, useProjects, type ProjectListValue } from "./projectContext";
import ProjectScopeProvider from "./ProjectScopeProvider";

vi.mock("../api/projectsApi", () => ({
  readProject: vi.fn((projectId: string) =>
    Promise.resolve({
      project: { projectId, name: `Fictional ${projectId}`, installationOwned: false, basis: null },
      decisions: new Map(),
    }),
  ),
}));

const PROJECTS = ["project-a", "project-b"].map((projectId) => ({
  projectId,
  name: `Fictional ${projectId}`,
  installationOwned: false,
  basis: null,
}));
const LIST: ProjectListValue = {
  projects: { status: "loaded", value: PROJECTS },
  projectRefused: vi.fn(),
  readOverview: (projectId, _revision, signal) => readProject(projectId, signal),
  mayChoose: () => true,
  reloadProjects: () => undefined,
  decisionsRevision: () => 0,
  decisionsChanged: () => undefined,
};

afterEach(() => {
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

/** What a page reads: the project it is in, and that project's name once loaded. */
function Page() {
  const { selectedProjectId, selectedProject } = useProjects();
  return createElement(
    "p",
    null,
    `${selectedProjectId ?? "none"}:${selectedProject?.status === "loaded" ? selectedProject.value.project.name : "…"}`,
  );
}

async function render(...projects: (string | null)[]) {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => {
    root.render(
      createElement(
        ProjectListContext.Provider,
        { value: LIST },
        ...projects.map((projectId, index) =>
          createElement(ProjectScopeProvider, {
            key: index,
            projectId,
            outOfReach: createElement("p", null, "out of reach"),
            children: createElement(Page),
          }),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  return {
    texts: [...host.querySelectorAll("p")].map((line) => line.textContent),
    unmount: () => {
      act(() => {
        root.unmount();
      });
    },
  };
}

// Spec: Q-37 ("users can work in two projects in two tabs"): two tabs on two projects, side by side, each read
// their own project and ask the server about it, never the other tab's.
it("gives two tabs in two projects each their own project", async () => {
  const shown = await render("project-a", "project-b");
  expect(shown.texts).toEqual(["project-a:Fictional project-a", "project-b:Fictional project-b"]);
  expect(
    vi
      .mocked(readProject)
      .mock.calls.map(([projectId]) => projectId)
      .sort(),
  ).toEqual(["project-a", "project-b"]);
  shown.unmount();
});

// Spec: the orchestrator's answer of 19 Nov: losing access, the tab stays and says in place that the person can no
// longer open that project; a page outside every project is in none.
it("says so in place of the page for a project the person can't open, and is in none outside every project", async () => {
  const shown = await render("project-gone", null);
  expect(shown.texts).toEqual(["out of reach", "none:…"]);
  shown.unmount();
});

// Spec: the same answer: access that ended after the list was read says so too, by the server's refusal of the project.
it("says so in place of the page when the server refuses a project the list still shows", async () => {
  const refusal = {
    type: "urn:dmw:error:permission_denied",
    title: "",
    status: 403,
    detail: "",
    instance: "",
    code: "permission_denied",
    requestId: "",
    details: { reason: "project_access_ended" },
  };
  vi.mocked(readProject).mockRejectedValueOnce(new UiErrorException({ kind: "problem", problem: refusal }));
  const shown = await render("project-b");
  expect(shown.texts).toEqual(["out of reach"]);
  // The window's list hears the verdict, so nothing else names the project (Q-37).
  expect(LIST.projectRefused).toHaveBeenCalledWith("project-b");
  shown.unmount();
});
