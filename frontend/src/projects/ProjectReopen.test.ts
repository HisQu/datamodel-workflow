// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { refused } from "../api/access/decisionFixtures";
import { listProjects, readProject, type ProjectSummary } from "../api/projectsApi";
import { UiErrorException } from "../errors/uiError";
import { useProjectList, useProjects } from "./projectContext";
import ProjectProvider from "./ProjectProvider";
import ProjectScopeProvider, { type OutOfReachAnswer } from "./ProjectScopeProvider";

vi.mock("../api/projectsApi", () => ({ listProjects: vi.fn(), readProject: vi.fn() }));
vi.mock("../session/sessionContext", () => ({ useSession: () => ({ session: null }) }));
vi.mock("../session/sessionMachine", () => ({ sessionDecision: () => refused() }));

const PROJECT: ProjectSummary = {
  projectId: "0193f1a2-7c00-7000-8000-00000000c0de",
  name: "Fictional chronicle",
  installationOwned: false,
  basis: null,
};
const LACKS_VIEW = {
  action: "read_project",
  resource_kind: "project",
  refusal: "missing_permission",
  concern: "viewer",
  remedy: { needs: "view", holders: [], holder_groups: [], deciders: [], can_request: true },
};
const refusal = () =>
  new UiErrorException({
    kind: "problem",
    problem: {
      type: "",
      title: "",
      status: 403,
      detail: "",
      instance: "",
      code: "permission_denied",
      requestId: "",
      details: LACKS_VIEW,
    },
  });

/** Who may do what in the project changed: as a page in another tab, or the window, says it. */
function Notifier() {
  const { decisionsChanged } = useProjectList();
  return createElement(
    "button",
    {
      onClick: () => {
        decisionsChanged(PROJECT.projectId);
      },
    },
    "changed",
  );
}
function changed() {
  act(() => {
    container.querySelector("button")?.click();
  });
}
/** What the scope shows, the Notifier's button aside. */
const shown = () => container.querySelector("p")?.textContent;
function Page() {
  const { selectedProject } = useProjects();
  return createElement("p", null, selectedProject?.status === "loaded" ? selectedProject.value.project.name : "…");
}
const outOfReach = (why: OutOfReachAnswer) =>
  createElement("p", null, why.reading ? "reading" : `out of reach, ask: ${String(why.refusal?.remedy?.canRequest)}`);

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.clearAllMocks();
});

const settle = () =>
  act(async () => {
    for (let turn = 0; turn < 6; turn += 1) await Promise.resolve();
  });

// Spec: PB-1 with Q-37: a person refused a project, then granted it, sees it open in the same window once its read
// succeeds, without reloading the page; the server's newer answer wins again when access ends.
it("opens a refused project in the same window once a grant lets its read succeed, and closes it when revoked", async () => {
  vi.mocked(listProjects).mockResolvedValue([]);
  vi.mocked(readProject).mockRejectedValue(refusal());
  act(() => {
    root.render(
      createElement(ProjectProvider, {
        workedIn: null,
        children: [
          createElement(Notifier, { key: "notifier" }),
          createElement(ProjectScopeProvider, {
            key: "scope",
            projectId: PROJECT.projectId,
            outOfReach,
            children: createElement(Page),
          }),
        ],
      }),
    );
  });
  await settle();
  expect(shown()).toBe("out of reach, ask: true");

  // A manager granted the request: the next read succeeds and the server's list now shows the project.
  vi.mocked(readProject).mockResolvedValue({ project: PROJECT, decisions: new Map() });
  vi.mocked(listProjects).mockResolvedValue([PROJECT]);
  changed();
  await settle();
  expect(shown()).toBe(PROJECT.name);
  expect(listProjects).toHaveBeenCalledTimes(2);

  // Access ended again: the newer refusal wins over the list read before it.
  vi.mocked(readProject).mockRejectedValue(refusal());
  changed();
  await settle();
  expect(shown()).toBe("out of reach, ask: true");
  expect(listProjects).toHaveBeenCalledTimes(2);
});
