// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import CardDetails from "./CardDetails";
import { RunStepDetails } from "./runStepDetails";

// Spec: the 3 Nov taste finding, the orchestrator's follow-up 2 (shot de-6): on the run graph, what a card shows of its Run
// scrolls with the card's own lines in one area, so neither is cut off at half the card's height, in either language.

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("react-router", () => ({ Link: ({ children }: { children: unknown }) => children }));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({ readAuthoredItem: () => new Promise(() => undefined) }));

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(() => {
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
});

it("puts the Run's lines in the card's one scrolling list", () => {
  const catalogue = fixtureCatalogue();
  const node = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set()).nodes.find((candidate) => candidate.kind === "step" && candidate.progressKey !== null);
  expect(node).toBeDefined();
  if (node === undefined) return;
  const runLines = () => createElement("div", { className: "contents", "data-testid": "run-lines" }, createElement("dt", null, "filled"), createElement("dd", null, "the part"));
  act(() => {
    root.render(createElement(RunStepDetails.Provider, { value: runLines }, createElement(CardDetails, { node, title: "A step", context: { catalogue, numberOf: () => null, previousStep: null, axes: null }, style: {} })));
  });

  const lists = container.querySelectorAll("dl.app-flow-details-lines");
  expect(lists).toHaveLength(1);
  expect(lists[0]?.querySelector('[data-testid="run-lines"]')).not.toBeNull();
});
