// @vitest-environment happy-dom
// Spec: content.md D-8 ("an imported module must be added as an item"), IM-RULES P-B ("actions, not dead displays.
// Something unavailable says why, and where it can be done") and IM-DATA-MODEL, 15 Nov 20:17 (it works "or DMW says
// plainly that it does not"); design note of 22 Dec, slice A. On the newest version the warning offers the import Run
// for each module, as the server lets the person start it, and tells a project that follows no repository that the
// first one cannot be added here yet. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import type { Decision } from "../../../api/access/decisions";
import type { OntologyModule } from "../../../api/content/ontologyApi";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import MissingImports from "./MissingImports";

interface Served {
  decision: Decision | null;
  workflow: string | null;
}
interface Prepared {
  readonly intent: unknown;
  readonly options: unknown;
}
const { served, prepared } = vi.hoisted(() => {
  const initial: Served = { decision: null, workflow: null };
  const none: Prepared[] = [];
  return { served: initial, prepared: none };
});
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({}),
  servedProjectDecision: () => served.decision,
}));
vi.mock("../../threads", () => ({
  useShippedWorkflow: () => ({
    state: {
      status: "loaded",
      value: { workflow: served.workflow === null ? null : { reference: served.workflow } },
    },
    reload: () => undefined,
  }),
  useThreadPreparation: () => ({
    prepare: (intent: unknown, options: unknown) => prepared.push({ intent, options }),
  }),
  useHerePath: () => "/data-model",
}));

const ALLOWED: Decision = { refusal: null, concern: null, remedy: null, projectId: "harbours" };
const REFUSED: Decision = { refusal: "missing_permission", concern: "viewer", remedy: null, projectId: "harbours" };

function module(name: string, missingImports: readonly string[]): OntologyModule {
  return {
    reference: `${name}@1`,
    itemId: name,
    name,
    graph: "model",
    core: false,
    library: null,
    release: null,
    upstream: null,
    missingImports,
    header: null,
  };
}

const MODULES = [module("harbour.ttl", ["https://example.org/fictional/places"]), module("ships.ttl", [])];

beforeAll(async () => {
  await i18n.changeLanguage("en");
});

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
  served.decision = ALLOWED;
  served.workflow = "workflow:import@3";
  prepared.length = 0;
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

function rendered(newest: string | null, followsRepository: boolean): void {
  const props = { modules: MODULES, projectId: "harbours", newest, followsRepository };
  act(() => {
    root.render(withWorkspace(createElement(MemoryRouter, null, createElement(MissingImports, props))));
  });
}

function addButtons(): HTMLButtonElement[] {
  return [...container.querySelectorAll("button")].filter((button) => button.textContent === "Add as a module …");
}

it("offers each module that misses an import the import Run at the newest version, the IRI beside it", () => {
  rendered("harbours@abc", true);

  const buttons = addButtons();
  expect(buttons).toHaveLength(1);
  expect(buttons[0]?.getAttribute("aria-label")).toBe("Add as a module, an import of harbour.ttl");
  expect(buttons[0]?.closest("li")?.textContent).toContain("https://example.org/fictional/places");
  expect(container.textContent).toContain("must be in a repository this project already follows");

  act(() => {
    buttons[0]?.click();
  });

  expect(prepared).toHaveLength(1);
  expect(prepared[0]?.intent).toMatchObject({
    kind: "run",
    projectId: "harbours",
    workflow: "workflow:import@3",
    contentVersion: "harbours@abc",
    inputValues: {},
  });
  expect(prepared[0]?.options).toEqual({ placement: "newTab" });
});

it("tells a project that follows no repository that it cannot add one here yet, and offers no Run", () => {
  rendered("harbours@abc", false);

  expect(addButtons()).toHaveLength(0);
  expect(container.textContent).toContain("https://example.org/fictional/places");
  expect(container.textContent).toContain(
    "This project follows no repository yet, and adding the first one is not possible on this page yet.",
  );
});

it("offers nothing to add on an older version, which takes no additions", () => {
  rendered(null, true);

  expect(addButtons()).toHaveLength(0);
  expect(container.textContent).toContain("https://example.org/fictional/places");
  expect(container.textContent).not.toContain("already follows");
  expect(container.textContent).not.toContain("follows no repository");
});

it("prepares nothing for a person the server does not let start the Run", () => {
  served.decision = REFUSED;
  rendered("harbours@abc", true);

  for (const button of container.querySelectorAll("button")) {
    act(() => {
      button.click();
    });
  }

  expect(prepared).toEqual([]);
  expect(addButtons()).toHaveLength(1);
  expect(container.textContent).toContain("https://example.org/fictional/places");
});

it("says why the button does nothing where the project's library ships no import Workflow", () => {
  served.workflow = null;
  rendered("harbours@abc", true);

  const button = addButtons()[0];
  expect(button?.getAttribute("aria-disabled")).toBe("true");
  act(() => {
    button?.click();
  });

  expect(prepared).toEqual([]);
  const described = button?.getAttribute("aria-describedby");
  const reason = [...container.querySelectorAll("[id]")].find((element) => element.id === described);
  expect(reason?.textContent).toContain("predates the import process schema");
});

it("is not shown while every import is held", () => {
  const props = { modules: [module("ships.ttl", [])], projectId: "harbours", newest: "harbours@abc" };
  act(() => {
    root.render(createElement(MissingImports, { ...props, followsRepository: true }));
  });

  expect(container.textContent).toBe("");
});
