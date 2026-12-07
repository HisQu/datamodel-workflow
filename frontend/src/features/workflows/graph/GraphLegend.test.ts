// @vitest-environment happy-dom
// Spec: F112 (Johannes, 29 Oct: "This legend is compeltely useless"), IM-WORKFLOW-EDITOR's
// legend: short, each mark said once, each meaning shown with its mark, the step-kind icons
// included. A step kind's meaning is said for historians, never the ontology's formal text.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { holdServedKindAxes } from "../model/processFixtures";
import GraphLegend from "./GraphLegend";

// Spec: G-S2: editing the Help glossary changes the legend's explanation too.
vi.mock("../../help/content/en/glossary.md?raw", async (importOriginal) => {
  const source = await importOriginal<{ default: string }>();
  return { default: source.default.replace("Gives the agent a task.", "Updated glossary agent explanation.") };
});

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  holdServedKindAxes();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => {
    root.render(createElement(GraphLegend));
    await Promise.resolve();
  });
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
});

const entries = () => [...container.querySelectorAll<HTMLLIElement>(".app-flow-legend li")];
const open = async () => {
  const toggle = container.querySelector<HTMLButtonElement>(".app-flow-legend-toggle");
  await act(async () => { toggle?.click(); await Promise.resolve(); });
};

describe("the Workflow graph's legend (F112)", () => {

  it("says what each kind implies on both step axes once, in its meaning, never twice on the closed legend (WD-1+3, T1-5)", async () => {
    expect(entries().slice(0, 3).map((entry) => entry.title.split(". ").at(-1))).toEqual(["Person input needed · Without LLM.", "With LLM.", "Without LLM."]);
    // Only the hand's own entry names it; the person step's mark doesn't repeat it.
    expect(entries().slice(0, 3).filter((entry) => entry.textContent.includes(i18n.t("workflows.axes.needsPerson")))).toEqual([]);
    // says the person mark once, after the kinds: a step that needs a person's input (WD-1+3).
    {
      const person = entries()[3];
      expect(person?.querySelector('[role="img"]')?.getAttribute("aria-label")).toBe(i18n.t("workflows.axes.needsPerson"));
      expect(entries().filter((entry) => entry.querySelector(".app-step-person-input") !== null)).toHaveLength(1);
      await open();
      expect(entries()[3]?.querySelector(".app-flow-legend-meaning")?.textContent).toBe(i18n.t("workflows.legend.meanings.personInput"));
    }
  });
});
