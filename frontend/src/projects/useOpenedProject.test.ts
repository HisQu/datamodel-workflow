// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { useOpenedProject } from "./useOpenedProject";

const selectProject = vi.fn();
const tab = { isActive: true };
vi.mock("./projectContext", () => ({ useProjects: () => ({ selectProject }) }));
vi.mock("../shell/workspace", () => ({ useWorkspace: () => tab }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); vi.clearAllMocks(); });

function Page({ projectId }: { projectId: string | null }) {
  useOpenedProject(projectId);
  return null;
}
async function show(projectId: string | null, isActive: boolean) {
  tab.isActive = isActive;
  await act(async () => { root.render(createElement(Page, { projectId })); await Promise.resolve(); });
}

// Spec: W-05, Sol S1: a page in a work tab chooses its project only while that tab is worked in (F90).
it("chooses the page's project in the tab worked in, not from a tab behind it, and again when its tab returns", async () => {
  await show(null, false);
  await show("project-a", false);
  expect(selectProject).not.toHaveBeenCalled();

  await show("project-a", true);
  expect(selectProject).toHaveBeenCalledExactlyOnceWith("project-a");
  // A choice from the menu while the tab stays active is kept.
  await show("project-a", true);
  expect(selectProject).toHaveBeenCalledOnce();

  await show("project-a", false);
  await show("project-a", true);
  expect(selectProject).toHaveBeenCalledTimes(2);
});
