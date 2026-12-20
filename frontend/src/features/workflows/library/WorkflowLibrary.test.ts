// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listedWorkflow } from "../list/workflowListFixtures";
import WorkflowLibrary from "./WorkflowLibrary";

const LISTED = [
  listedWorkflow("modelling", { fromBasis: true }),
  listedWorkflow("prepare", { fromBasis: true, partOf: [{ reference: "modelling@1", name: "modelling" }] }),
  listedWorkflow("own"),
];
vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../api/content/workflowsApi", () => ({
  listWorkflows: () => Promise.resolve({ version: "fictional", workflows: LISTED }),
}));
vi.mock("../../../api/threads/threadsApi", () => ({ listRecentWorkflows: () => Promise.resolve([]) }));
vi.mock("../../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../../api/userPreferencesApi");
  return {
    useUserPreferences: () => ({ status: "loaded", saving: false, preferences: DEFAULT_USER_PREFERENCES }),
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
});

/** The sidebar as the shell mounts it: under a router with no routes of its own, at `address`. */
async function renderAt(address: string) {
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          { initialEntries: [address] },
          createElement(WorkflowLibrary, { projectId: "fictional-project" }),
        ),
      ),
    );
    await Promise.resolve();
  });
}
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
});

// Spec: F111 (F97): the Workflows sidebar is grouped as the Thread view's chooser is, a star on each Workflow; one list
// (`WorkflowGroupList`, its own test), not a second, flat one. The open Workflow, read from the address, is marked and its folded group open.
it("groups the sidebar's Workflows as every Workflow list, each a link with its star beside it, the open one marked", async () => {
  await renderAt("/workflows/prepare@1");
  // The folded parts still show the open one (#251).
  expect(container.querySelector('section a[aria-current="page"]')?.textContent).toContain("prepare");
  const links = [...container.querySelectorAll("a")];
  expect(links.map((link) => link.parentElement?.querySelectorAll("button[aria-pressed]").length)).toEqual([1, 1, 1]);
  // A star is a button beside the Workflow's link, never inside it.
  expect(container.querySelector("a button")).toBeNull();
});
