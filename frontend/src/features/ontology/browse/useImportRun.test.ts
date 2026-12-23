// @vitest-environment happy-dom
// Spec: ADR-0026 D6 (work starts as a Run) and the design note of 22 Dec, slice A: the data model page prepares the
// Run of the project's import Workflow, found by its purpose, at the version shown, in a new tab, with the inputs the
// control names; who may start it is the server's `propose_change` decision, and nobody is offered it before that
// decision is known. Fictional data.
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Decision } from "../../../api/access/decisions";
import { useImportRun, type ImportRun } from "./useImportRun";

const { asked, prepared, served } = vi.hoisted(() => {
  const calls: { purposes: unknown[][]; actions: unknown[] } = { purposes: [], actions: [] };
  const intents: unknown[][] = [];
  const state: { decision: Decision | null; status: "loading" | "loaded" } = { decision: null, status: "loaded" };
  return { asked: calls, prepared: intents, served: state };
});
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({}),
  servedProjectDecision: (_context: unknown, projectId: unknown, action: unknown) => {
    asked.actions.push([projectId, action]);
    return served.decision;
  },
}));
vi.mock("../../threads", () => ({
  useShippedWorkflow: (...args: unknown[]) => {
    asked.purposes.push(args);
    return {
      state:
        served.status === "loading"
          ? { status: "loading" }
          : { status: "loaded", value: { workflow: { reference: "import@3" }, contentVersion: "harbours@abc" } },
      reload: () => undefined,
      refresh: () => undefined,
    };
  },
  useThreadPreparation: () => ({ prepare: (...args: unknown[]) => prepared.push(args) }),
  useHerePath: () => "/p/harbours/data-model",
}));

const ALLOWED: Decision = { refusal: null, concern: null, remedy: null, projectId: "harbours" };

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
  asked.purposes.length = 0;
  asked.actions.length = 0;
  prepared.length = 0;
  served.decision = ALLOWED;
  served.status = "loaded";
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

function Probe({ onRun }: { readonly onRun: (run: ImportRun) => void }) {
  const run = useImportRun("harbours");
  useEffect(() => {
    onRun(run);
  });
  return null;
}

function mounted(): ImportRun {
  const runs: ImportRun[] = [];
  act(() => {
    root.render(createElement(Probe, { onRun: (run) => runs.push(run) }));
  });
  const run = runs.at(-1);
  if (run === undefined) throw new Error("the hook did not run");
  return run;
}

it("finds the import Workflow by its purpose and asks the server whether the person may propose a change", () => {
  const found = mounted();

  expect(asked.purposes).toContainEqual(["harbours", "import_upstream"]);
  expect(asked.actions).toContainEqual(["harbours", "propose_change"]);
  expect(found.starting).toEqual(ALLOWED);
});

it("prepares the Run at the version shown, in a new tab, with exactly the inputs the control names", () => {
  mounted().prepare("harbours@abc", { version: "main" });

  expect(prepared).toEqual([
    [
      {
        kind: "run",
        projectId: "harbours",
        returnTo: "/p/harbours/data-model",
        workflow: "import@3",
        contentVersion: "harbours@abc",
        entries: [],
        corpusVersion: null,
        inputValues: { version: "main" },
      },
      { placement: "newTab" },
    ],
  ]);
});

it("offers nothing while the server's decision is unknown: refused about where things are, so not shown", () => {
  served.decision = null;

  const found = mounted();

  expect(found.starting.refusal).not.toBeNull();
  expect(found.starting.concern).toBe("state");
});

it("prepares nothing before the Workflow is read", () => {
  served.status = "loading";

  const found = mounted();
  found.prepare("harbours@abc", {});

  expect(found.workflow).toBeUndefined();
  expect(prepared).toEqual([]);
});
