// @vitest-environment happy-dom
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../i18n";
import { useWorkspaceOwner, type WorkspaceOwner } from "./useWorkspaceOwner";

vi.mock("../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null, selectProject: vi.fn() }) }));
vi.mock("../../theme/themeContext", () => ({ useTheme: () => ({ theme: "light", setTheme: vi.fn() }) }));

let host: HTMLDivElement;
let root: Root;
let owner: WorkspaceOwner | null = null;
let address = "";

function Probe() {
  const workspaceOwner = useWorkspaceOwner();
  const location = useLocation();
  useEffect(() => {
    owner = workspaceOwner;
    address = `${location.pathname}${location.search}`;
  });
  return null;
}

async function render(start: string) {
  await act(async () => { root.render(createElement(MemoryRouter, { initialEntries: [start] }, createElement(Probe))); await Promise.resolve(); });
}
const current = () => {
  if (owner === null) throw new Error("not rendered");
  return owner;
};

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  window.matchMedia = vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })) as unknown as typeof window.matchMedia;
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  host.remove();
  owner = null;
});

// Spec: F53: the split button, with both panes open, keeps the active pane and closes the other.
it("closes the split keeping the active pane: the second pane's page moves into the main pane", async () => {
  await render("/threads/t1?split=%2Fdocuments%2Fd1");
  await act(async () => { current().activate("side"); await Promise.resolve(); });
  await act(async () => { current().toggleSplit(); await Promise.resolve(); });
  expect(address).toBe("/documents/d1");
  expect(current().state).toMatchObject({ side: null, active: "main" });
});

it("closes the split keeping the main pane while it is the active one", async () => {
  await render("/threads/t1?split=%2Fdocuments%2Fd1");
  await act(async () => { current().toggleSplit(); await Promise.resolve(); });
  expect(address).toBe("/threads/t1");
  expect(current().state.side).toBeNull();
});
