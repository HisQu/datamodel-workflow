// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../i18n";
import ProjectSettingsLayout from "./ProjectSettingsLayout";

let selectedProjectId = "earlier";
// The tab's project scope holds the overview Settings shows; Settings asks it to read again once on opening.
const refreshSelectedProject = vi.hoisted(() => vi.fn());
vi.mock("../projectContext", () => ({
  useProjects: () => ({
    selectedProjectId,
    selectedProject: {
      status: "loaded",
      value: {
        project: { projectId: selectedProjectId, name: `Fictional ${selectedProjectId}` },
        decisions: new Map(),
      },
    },
    refreshSelectedProject,
  }),
}));
const titles = vi.hoisted(() => [] as unknown[]);
vi.mock("../../shell/workspace", () => ({
  useWorkspace: () => ({ isActive: true }),
  useTabTitle: (shows: unknown) => {
    titles.push(shows);
  },
}));
vi.mock("../../api/settingsApi", () => ({ readProjectSettings: vi.fn(() => new Promise(() => undefined)) }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  host.remove();
  vi.clearAllMocks();
});

/** The settings of `projectId`, the project its tab's address names (Q-37). */
async function open(projectId: string) {
  selectedProjectId = projectId;
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        { initialEntries: ["/settings"] },
        createElement(
          Routes,
          null,
          createElement(Route, { path: "/settings", element: createElement(ProjectSettingsLayout) }),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
}

// Spec: IM-SHELL "Tab titles name what the tab shows" and finding C6 (permissions slice 4, 2 Nov): a project's
// settings tab read "Projects", as the project list's tab beside it; it says the page's heading instead.
it("names its tab after the project whose settings show", async () => {
  titles.length = 0;
  await open("other");
  expect(titles).toContainEqual({ kind: "other", name: "Settings of Fictional other" });
});

// Spec: the orchestrator's answer of 19 Nov (N4): Settings shows the overview the tab's scope holds, and reads it
// again on opening, so a project lost while its tab was open shows the scope's notice there too.
it("asks the tab's project scope to read the project again on opening, instead of reading it itself", async () => {
  await open("other");
  expect(refreshSelectedProject).toHaveBeenCalledTimes(1);
});
