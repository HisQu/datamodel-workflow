// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import ThreadsHome from "./ThreadsHome";

/** `/threads` is no inbox page: it becomes a new Thread's preparation, as T3 Code's draft (F108, F110). Fictional data only. */

const { chosen, prepare } = vi.hoisted(() => ({ chosen: { core: false }, prepare: vi.fn() }));

vi.mock("react-i18next", async () => {
  const { createElement: element } = await import("react");
  return {
    useTranslation: () => ({ t: (key: string) => key }),
    Trans: ({ i18nKey, components }: { i18nKey: string; components?: Record<string, ReactNode> }) =>
      element("span", null, i18nKey, ...Object.values(components ?? {})),
  };
});
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({
    projects: { status: "loading" },
    selectedProjectId: "project",
    selectedProject: {
      status: "loaded",
      value: {
        project: { projectId: "project", name: "Fictional", installationOwned: chosen.core, basis: null },
        decisions: new Map(),
      },
    },
  }),
  chosenProjectDecision: (_projects: unknown, action: string) =>
    action === "propose_change" && !chosen.core
      ? { refusal: null, concern: null, remedy: null, projectId: "project" }
      : { refusal: "missing_permission", concern: "viewer", remedy: null, projectId: "project" },
}));
vi.mock("../prepare/useThreadPreparation", () => ({ useThreadPreparation: () => ({ prepare }) }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  chosen.core = false;
  prepare.mockClear();
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

function Where() {
  const location = useLocation();
  return createElement("output", null, `${location.pathname}${location.search}`);
}

function show() {
  act(() => {
    root.render(
      createElement(
        MemoryRouter,
        { initialEntries: ["/threads"] },
        createElement(
          Routes,
          null,
          createElement(Route, { path: "/threads", element: createElement(ThreadsHome) }),
          createElement(Route, { path: "*", element: createElement(Where) }),
        ),
      ),
    );
  });
}

it("becomes a new Thread's preparation in place, through the one entry New Thread uses (F108, F110)", () => {
  show();
  expect(prepare).toHaveBeenCalledWith(
    expect.objectContaining({ kind: "run", projectId: "project", returnTo: null, workflow: null }),
    { inPlace: true },
  );
});

it("in the read-only DMW core, says why nothing starts instead (F107)", () => {
  chosen.core = true;
  show();
  expect(prepare).not.toHaveBeenCalled();
  expect(host.textContent).toContain("threads.start.coreReadOnly");
});
