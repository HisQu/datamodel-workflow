// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import { readProject } from "../api/projectsApi";
import { UiErrorException } from "../errors/uiError";
import { ProjectListContext, useProjects, type ProjectListValue } from "./projectContext";
import ProjectScopeProvider, { type OutOfReachAnswer } from "./ProjectScopeProvider";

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

/** What the scope hands the page out of reach: still reading, nothing to ask for, or where to ask for what. */
function shownAs(why: OutOfReachAnswer): string {
  if (why.reading) return "reading";
  const remedy = why.refusal?.remedy ?? null;
  if (why.refusal === null || remedy === null) return "out of reach";
  return `ask in ${why.refusal.projectId ?? "the installation"} for ${remedy.needs}: ${String(remedy.canRequest)}`;
}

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
            outOfReach: (why: OutOfReachAnswer) => createElement("p", null, shownAs(why)),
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

/** The server's refusal of a project's read, as `require` serves it (accounts.md GS-8). */
function refused(code: string, details: Record<string, unknown>, status = 403) {
  return new UiErrorException({
    kind: "problem",
    problem: { type: "", title: "", status, detail: "", instance: "", code, requestId: "", details },
  });
}

const LACKS_VIEW = {
  action: "read_project",
  resource_kind: "project",
  refusal: "missing_permission",
  concern: "viewer",
  remedy: { needs: "view", holders: [], holder_groups: [], deciders: [], can_request: true },
};

// Spec: FR-ACCESS-5 ("wherever an action is refused for a missing permission, the person sees which one … and may
// ask for it"): a project's read refused for lacking View hands on the refusal, to be asked for in the project this
// scope asked about, never one the answer names.
it("hands a refusal for lacking View on, to be asked for in the project it asked about", async () => {
  vi.mocked(readProject).mockRejectedValueOnce(refused("permission_denied", { ...LACKS_VIEW, project_id: "other" }));
  const shown = await render("project-gone");
  expect(shown.texts).toEqual(["ask in project-gone for view: true"]);
  shown.unmount();
});

// Spec: GS-8 ("one installation setting switches it on or off") and F121 (a deleted project is gone for everyone):
// a refusal that can't be asked for says so, and a project that is gone hands on no refusal.
it("hands on a refusal that can't be asked for as it is, and none for a project that is gone", async () => {
  const off = { ...LACKS_VIEW, remedy: { ...LACKS_VIEW.remedy, can_request: false } };
  vi.mocked(readProject)
    .mockRejectedValueOnce(refused("permission_denied", off))
    .mockRejectedValueOnce(refused("resource_not_found", {}, 404));
  const shown = await render("project-gone", "project-deleted");
  expect(shown.texts).toEqual(["ask in project-gone for view: false", "out of reach"]);
  shown.unmount();
});

// Spec: the page says why only once the server has answered, so it never first says the project may be deleted.
it("says it is still reading while the project's read is awaited", async () => {
  vi.mocked(readProject).mockReturnValueOnce(new Promise(() => undefined));
  const shown = await render("project-gone");
  expect(shown.texts).toEqual(["reading"]);
  shown.unmount();
});
