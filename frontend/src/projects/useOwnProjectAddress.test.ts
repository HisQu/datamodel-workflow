// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { useOwnProjectAddress } from "./useOwnProjectAddress";

const opened = vi.hoisted(() => [] as unknown[][]);
const tab = vi.hoisted(() => ({ project: "project-a" }));
vi.mock("../shell/workspace", () => ({ useWorkspace: () => ({ open: (...call: unknown[]) => { opened.push(call); } }) }));
vi.mock("./projectContext", () => ({ useProjects: () => ({ selectedProjectId: tab.project }) }));

afterEach(() => { opened.length = 0; });

function RunPage({ ownProject }: { ownProject: string | null }) {
  useOwnProjectAddress(ownProject);
  return null;
}

async function show(ownProject: string | null) {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const root = createRoot(document.createElement("div"));
  await act(async () => {
    // The tab's router routes the place without its project, as its basename does.
    root.render(createElement(MemoryRouter, { initialEntries: ["/threads/run-1?step=review#4"] }, createElement(RunPage, { ownProject })));
    await Promise.resolve();
  });
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
}

// Spec: Q-37; the 19 Nov review: a Run loaded by its ID under another project's address re-targeted that project's
// pages. A Run opened under another project's address moves to its own, in place of that address.
it("moves a Run opened under another project's address to its own project's address", async () => {
  await show("project-b");
  expect(opened).toEqual([["/p/project-b/threads/run-1?step=review#4", { placement: "active", replace: true }]]);
});

it("stays where it is in its own project, and while its project is unknown", async () => {
  await show("project-a");
  await show(null);
  expect(opened).toEqual([]);
});
