// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import ThreadsSidebar from "./ThreadsSidebar";

/** New Thread is never hidden without saying why (F107, P-B). Fictional data only. */

const { chosen, prepare } = vi.hoisted(() => ({ chosen: { core: false, mayPropose: true }, prepare: vi.fn() }));

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({
    selectedProjectId: "project",
    selectedProject: { status: "loaded", value: { project: { projectId: "project", name: "Fictional", installationOwned: chosen.core, basis: null }, permittedActions: new Set(chosen.mayPropose ? ["propose_change"] : []) } },
  }),
  chosenProjectPermits: (_projects: unknown, action: string) => action === "propose_change" && chosen.mayPropose,
}));
vi.mock("../prepare/useThreadPreparation", () => ({ useThreadPreparation: () => ({ prepare }) }));
vi.mock("../data/useMemberNames", () => ({ useMemberNames: () => ({ members: [], currentUserId: "u", nameOf: (id: string) => id }) }));
vi.mock("../data/useProjectThreads", () => ({ useProjectThreads: () => ({ state: { status: "loaded", value: [] }, reload: vi.fn() }) }));
vi.mock("../data/useThreadPlacements", () => ({ useThreadPlacements: () => ({ byThread: new Map(), now: 0, error: null, place: vi.fn(), drop: vi.fn() }) }));
vi.mock("../hosting/HostOfferInbox", () => ({ default: () => null }));
vi.mock("./ProjectInbox", () => ({ SidebarWaitingForYou: () => null }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  chosen.core = false;
  chosen.mayPropose = true;
  prepare.mockClear();
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
});

function show() {
  act(() => { root.render(createElement(MemoryRouter, null, createElement(ThreadsSidebar))); });
}

it("says in the read-only DMW core why nothing starts, and where work starts (F107)", () => {
  chosen.core = true;
  chosen.mayPropose = false;
  show();
  expect(host.textContent).toContain("threads.start.coreReadOnly");
  expect(host.querySelector('a[href="/projects"]')).not.toBeNull();
  expect(host.textContent).not.toContain("threads.prepare.run.newThread");
});

it("says why when the person's role can't start Threads", () => {
  chosen.mayPropose = false;
  show();
  expect(host.textContent).toContain("threads.start.notPermitted");
});

it("starts a new Thread in the Thread view's preparation, as the one entry (F110)", () => {
  show();
  const button = [...host.querySelectorAll("button")].find((element) => element.textContent.includes("threads.prepare.run.newThread"));
  act(() => { button?.click(); });
  expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ kind: "run", projectId: "project", returnTo: null, workflow: null }));
});
