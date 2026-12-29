// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { ItemNameContext, type ItemNameCache } from "../../items";
import { ANNOTATE_AND_MODEL, fixtureCatalogue, fixtureWorkflow } from "../model/processFixtures";
import { workflowGraph } from "../model/workflowGraph";
import CardDetails from "./CardDetails";
import { RunStepDetails } from "./runStepDetails";

vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: () => new Promise(() => undefined),
}));

// Spec: P-F (no ID on screen) and the UI wording brief, item 3, with Sol r1 S1: an agent step's open card names its
// skill by the skill's name once read; while it is read, or if it can't be, a word stands there, never the item's ID.
it.each([
  ["while the name is read", () => new Promise<string | null>(() => undefined), "Skill"],
  ["when it can't be read", () => Promise.resolve(null), "Skill"],
  ["once it is read", () => Promise.resolve("ontology-lookup"), "ontology-lookup"],
])("names a skill on the open card %s", async (_when, nameOf, shown) => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const catalogue = fixtureCatalogue();
  const original = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set()).nodes.find(
    (candidate) => candidate.kind === "step" && candidate.step?.definition.kind === "agent",
  );
  if (original?.kind !== "step" || original.step?.definition.kind !== "agent")
    throw new Error("fixture has an agent step");
  const node = {
    ...original,
    step: {
      ...original.step,
      definition: { ...original.step.definition, skills: [{ skill: "fictional-lookup@1", use: "offered" as const }] },
    },
  };
  const names = { nameOf } as unknown as ItemNameCache;
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        withWorkspace(
          createElement(
            MemoryRouter,
            null,
            createElement(
              ItemNameContext.Provider,
              { value: names },
              createElement(CardDetails, {
                node,
                title: node.step.definition.name,
                context: { catalogue, numberOf: () => null, previousStep: null, axes: null },
                style: {},
              }),
            ),
          ),
        ),
      );
      await Promise.resolve();
    });
    await act(async () => {
      await Promise.resolve();
    });
    const skills =
      [...container.querySelectorAll("dt")].find((term) => term.textContent === "Skills")?.nextElementSibling
        ?.textContent ?? "";
    expect(skills).toContain(shown);
    expect(skills).not.toMatch(/fictional/);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

// Spec: the 3 Nov taste finding, the orchestrator's follow-up 2 (shot de-6): on the run graph, what a card shows of its Run
// scrolls with the card's own lines in one area, so neither is cut off at half the card's height, in either language.
it("puts the Run's lines in the card's one scrolling list", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const catalogue = fixtureCatalogue();
  const node = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set()).nodes.find(
    (candidate) => candidate.kind === "step" && candidate.progressKey !== null,
  );
  if (node === undefined) throw new Error("fixture has a step");
  const names = { nameOf: () => new Promise<string | null>(() => undefined) } as unknown as ItemNameCache;
  const runLines = () =>
    createElement(
      "div",
      { className: "contents", "data-testid": "run-lines" },
      createElement("dt", null, "filled"),
      createElement("dd", null, "the part"),
    );
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        withWorkspace(
          createElement(
            MemoryRouter,
            null,
            createElement(
              ItemNameContext.Provider,
              { value: names },
              createElement(
                RunStepDetails.Provider,
                { value: runLines },
                createElement(CardDetails, {
                  node,
                  title: "A step",
                  context: { catalogue, numberOf: () => null, previousStep: null, axes: null },
                  style: {},
                }),
              ),
            ),
          ),
        ),
      );
      await Promise.resolve();
    });
    const lists = container.querySelectorAll("dl.app-flow-details-lines");
    expect(lists).toHaveLength(1);
    expect(lists[0]?.querySelector('[data-testid="run-lines"]')).not.toBeNull();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
