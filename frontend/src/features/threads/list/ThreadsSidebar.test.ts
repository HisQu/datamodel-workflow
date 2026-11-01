// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import ThreadsSidebar from "./ThreadsSidebar";

/** New Thread is never hidden without saying why (F107, P-B). Fictional data only. */

const { chosen, prepare, retry } = vi.hoisted(() => ({ chosen: { core: false, mayPropose: true, failed: false }, prepare: vi.fn(), retry: vi.fn() }));

vi.mock("react-i18next", async () => {
  const { createElement: element } = await import("react");
  return {
    useTranslation: () => ({ t: (key: string) => key }),
    Trans: ({ i18nKey, components }: { i18nKey: string; components?: Record<string, ReactNode> }) => element("span", null, i18nKey, ...Object.values(components ?? {})),
  };
});
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({
    selectedProjectId: "project",
    selectedProject: chosen.failed
      ? { status: "failed", error: { kind: "serverUnreachable" } }
      : { status: "loaded", value: { project: { projectId: "project", name: "Fictional", installationOwned: chosen.core, basis: null }, decisions: new Map() } },
    refreshSelectedProject: retry,
  }),
  chosenProjectDecision: (_projects: unknown, action: string) => (action === "propose_change" && chosen.mayPropose
    ? { refusal: null, concern: null, remedy: null, projectId: "project" }
    : { refusal: "missing_permission", concern: "viewer", remedy: null, projectId: "project" }),
}));
vi.mock("../prepare/useThreadPreparation", () => ({ useThreadPreparation: () => ({ prepare }) }));
vi.mock("../data/useMemberNames", () => ({ useMemberNames: () => ({ members: [], currentUserId: "u", nameOf: (id: string) => id }) }));
vi.mock("../data/useProjectThreads", () => ({ useProjectThreads: () => ({ state: { status: "loaded", value: [] }, reload: vi.fn() }) }));
vi.mock("../data/useThreadPlacements", () => ({ useThreadPlacements: () => ({ byThread: new Map(), now: 0, error: null, place: vi.fn(), drop: vi.fn() }) }));
vi.mock("../hosting/HostOfferInbox", () => ({ default: () => null }));
vi.mock("./ProjectInbox", () => ({ default: () => null }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  chosen.core = false;
  chosen.mayPropose = true;
  chosen.failed = false;
  prepare.mockClear();
  retry.mockClear();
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

function newThreadButton(): HTMLButtonElement | undefined {
  return [...host.querySelectorAll("button")].find((element) => element.textContent.includes("threads.prepare.run.newThread"));
}

it("keeps New Thread in the read-only DMW core, unavailable, with the core's reason for screen readers and on focus (F107)", () => {
  chosen.core = true;
  chosen.mayPropose = false;
  show();
  const button = newThreadButton();
  expect(button?.getAttribute("aria-disabled")).toBe("true");
  const reason = host.querySelector(`[id="${button?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toContain("threads.start.coreReadOnly");
  act(() => { button?.click(); });
  expect(prepare).not.toHaveBeenCalled();
});

// Spec: GS-8: where a permission is missing, the served decision says why, not a role.
it("says why from the served decision when the person may not start Threads", () => {
  chosen.mayPropose = false;
  show();
  const reason = host.querySelector(`[id="${newThreadButton()?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toContain("refusals.missing_permission");
  act(() => { newThreadButton()?.click(); });
  expect(prepare).not.toHaveBeenCalled();
});

it("starts a new Thread in the Thread view's preparation, as the one entry (F110)", () => {
  show();
  const button = newThreadButton();
  expect(button?.hasAttribute("aria-disabled")).toBe(false);
  act(() => { button?.click(); });
  expect(prepare).toHaveBeenCalledWith(expect.objectContaining({ kind: "run", projectId: "project", returnTo: null, workflow: null }));
});

it("says when the project couldn't be read, with a retry, instead of hiding New Thread (Sol r1 S1)", () => {
  chosen.failed = true;
  show();
  const retryButton = [...host.querySelectorAll("button")].find((element) => element !== host.querySelector("button[aria-expanded]"));
  expect(retryButton).toBeDefined();
  act(() => { retryButton?.click(); });
  expect(retry).toHaveBeenCalled();
});
