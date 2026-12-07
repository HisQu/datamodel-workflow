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

vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({ readAuthoredItem: () => new Promise(() => undefined) }));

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
  const original = workflowGraph(fixtureWorkflow(ANNOTATE_AND_MODEL), catalogue, new Set()).nodes.find((candidate) => candidate.kind === "step" && candidate.step?.definition.kind === "agent");
  if (original?.kind !== "step" || original.step?.definition.kind !== "agent") throw new Error("fixture has an agent step");
  const node = { ...original, step: { ...original.step, definition: { ...original.step.definition, skills: [{ skill: "fictional-lookup@1", use: "offered" as const }] } } };
  const names = { nameOf } as unknown as ItemNameCache;
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(withWorkspace(createElement(MemoryRouter, null, createElement(ItemNameContext.Provider, { value: names },
        createElement(CardDetails, { node, title: node.step.definition.name, context: { catalogue, numberOf: () => null, previousStep: null, axes: null }, style: {} })))));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); });
    const skills = [...container.querySelectorAll("dt")].find((term) => term.textContent === "Skills")?.nextElementSibling?.textContent ?? "";
    expect(skills).toContain(shown);
    expect(skills).not.toMatch(/fictional/);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});
