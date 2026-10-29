// @vitest-environment happy-dom
// Spec: F112 (Johannes, 29 Oct: "This legend is compeltely useless"), IM-WORKFLOW-EDITOR's
// legend: short, each mark said once, each meaning shown with its mark, the step-kind icons
// included. A step kind's meaning is its class's definition in the process ontology.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import GraphLegend from "./GraphLegend";

vi.mock("../inputCards/typeWords", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  stepKindMeaning: (kind: string) => `the ontology's definition of ${kind}`,
}));

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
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

const entries = () => [...container.querySelectorAll(".app-flow-legend li")];
const open = async () => {
  const toggle = container.querySelector<HTMLButtonElement>(".app-flow-legend-toggle");
  await act(async () => { toggle?.click(); await Promise.resolve(); });
};

describe("the Workflow graph's legend (F112)", () => {
  it("starts with the three step kinds' marks, the marks a reader meets first", () => {
    const kinds = entries().slice(0, 3).map((entry) => entry.querySelector(".app-step-kind-mark")?.className ?? "");
    expect(kinds.map((name) => /app-step-kind-(person|agent|tool)/.exec(name)?.[1])).toEqual(["person", "agent", "tool"]);
  });

  it("shows each meaning inside the entry of its own mark once opened, in one list", async () => {
    expect(container.querySelector(".app-flow-legend-meaning")).toBeNull();
    await open();
    for (const entry of entries()) {
      expect(entry.querySelector(".app-flow-legend-mark")).not.toBeNull();
      expect(entry.querySelector(".app-flow-legend-meaning")).not.toBeNull();
    }
    expect(entries()[1]?.textContent).toContain("the ontology's definition of agent");
    expect(entries().find((entry) => entry.textContent.includes(i18n.t("workflows.legend.samples.then")))?.textContent)
      .toContain(i18n.t("workflows.legend.meanings.then"));
    expect(container.querySelectorAll("ul, dl")).toHaveLength(1);
  });
});
