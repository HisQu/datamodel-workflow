// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../i18n";
import { readProject } from "../../api/projectsApi";
import ProjectSettingsLayout from "./ProjectSettingsLayout";

const selectProject = vi.fn();
let selectedProjectId = "earlier";
vi.mock("../projectContext", () => ({ useProjects: () => ({ selectedProjectId, selectProject, refreshSelectedProject: vi.fn() }) }));
const titles = vi.hoisted(() => [] as unknown[]);
vi.mock("../../shell/workspace", () => ({ useWorkspace: () => ({ isActive: true }), useTabTitle: (shows: unknown) => { titles.push(shows); } }));
vi.mock("../../api/projectsApi", () => ({ readProject: vi.fn() }));
vi.mock("../../api/settingsApi", () => ({ readProjectSettings: vi.fn(() => new Promise(() => undefined)) }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); vi.clearAllMocks(); });

async function open(projectId: string) {
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: [`/projects/${projectId}/settings`] },
      createElement(Routes, null, createElement(Route, { path: "/projects/:projectId/settings", element: createElement(ProjectSettingsLayout) }))));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
}

// Spec: web-app.md WA-5 (27 Oct demo): the project menu follows the project whose settings show.
it("makes the page's project the chosen one once it loads", async () => {
  vi.mocked(readProject).mockResolvedValue({ project: { projectId: "other", name: "Fictional other" }, decisions: new Map() } as never);
  await open("other");
  expect(selectProject).toHaveBeenCalledExactlyOnceWith("other");
  // A later choice from the project menu, while this page stays open, is kept.
  selectedProjectId = "third";
  await open("other");
  expect(selectProject).toHaveBeenCalledOnce();
});

// Spec: IM-SHELL "Tab titles name what the tab shows" and finding C6 (permissions slice 4, 2 Nov): a project's
// settings tab read "Projects", as the project list's tab beside it; it says the page's heading instead.
it("names its tab after the project whose settings show", async () => {
  vi.mocked(readProject).mockResolvedValue({ project: { projectId: "other", name: "Fictional other" }, decisions: new Map() } as never);
  titles.length = 0;
  await open("other");
  expect(titles).toContainEqual({ kind: "other", name: "Settings of Fictional other" });
});

it("keeps the choice for a project the user cannot open", async () => {
  vi.mocked(readProject).mockRejectedValue(new Error("not found"));
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  await open("unknown");
  expect(selectProject).not.toHaveBeenCalled();
});
