// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { readThread } from "../../api/threads/threadsApi";
import { useThingInItsProject } from "./useThingInItsProject";

const opened = vi.hoisted(() => [] as unknown[][]);
vi.mock("./useWorkspace", () => ({ useWorkspace: () => ({ open: (...call: unknown[]) => { opened.push(call); } }) }));
vi.mock("../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project-a" }) }));
vi.mock("../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));

afterEach(() => { opened.length = 0; vi.clearAllMocks(); });

function TabPage() {
  useThingInItsProject();
  return null;
}

/** `place` shown in a tab of project-a, as its router routes it: without its project, which its basename holds. */
async function show(place: string) {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const root = createRoot(document.createElement("div"));
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: [place] }, createElement(TabPage)));
    await Promise.resolve();
  });
  for (let round = 0; round < 3; round++) await act(async () => { await Promise.resolve(); });
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
}

// Spec: Q-37; the 19 Nov review: a Run loaded by its ID under another project's address re-targeted that project's
// pages. A Run opened under another project's address moves to its own, in place of that address; the
// orchestrator's answer of 19 Nov: one resolver of a thing's project for this and for addresses without a project.
it("moves a Run opened under another project's address to its own project's address", async () => {
  vi.mocked(readThread).mockResolvedValue({ projectId: "project-b" } as never);
  await show("/threads/run-1?step=review#4");
  expect(opened).toEqual([["/p/project-b/threads/run-1?step=review#4", { placement: "active", replace: true }]]);
});

it("stays where it is for a thing of its own project, and asks nothing for a place that names no thing", async () => {
  vi.mocked(readThread).mockResolvedValue({ projectId: "project-a" } as never);
  await show("/threads/run-1");
  await show("/documents");
  expect(opened).toEqual([]);
  expect(vi.mocked(readThread).mock.calls).toHaveLength(1);
});
