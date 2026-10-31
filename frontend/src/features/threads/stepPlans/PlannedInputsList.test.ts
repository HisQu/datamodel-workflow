// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { literalType, processTerm } from "../../../api/content/processTerms";
import type { PlannedInput } from "../../../api/content/stepPlans";
import i18n from "../../../i18n";
import PlannedInputsList from "./PlannedInputsList";

/**
 * Spec: the 1a taste round (T2, the product lead, 31 Oct): an input's own editor, by its kind,
 * states its required state; the plan list's generic "enter a value" adds no second one for an
 * input a picker edits, and keeps it for a field. Fictional data only.
 */

vi.mock("../../search", () => ({ LibraryPicker: () => createElement("button", null, "picker") }));
vi.mock("../../knowledgeData/results/ResultPicker", () => ({ default: () => createElement("div", null, "result picker") }));
vi.mock("../../workflows/inputCards/itemFacts", () => ({ useItemFacts: () => new Map() }));

const TEXT = { type: literalType("string"), many: false, segmentType: null, holds: [] };
const ITEM_VERSION = { type: processTerm("ItemVersion"), many: false, segmentType: null, holds: [] };
const RESULT = { type: processTerm("RecordedResult"), many: false, segmentType: null, holds: [] };
const missing = (name: string, accepts: PlannedInput["accepts"], takesItem: boolean): PlannedInput => ({
  name, label: name, description: "", accepts, required: true, source: "missing", value: null, default: null, wiredFrom: null,
  takesValue: true, takesItem, lineages: [], itemKinds: [], asksPerson: true, asksEntry: false,
});

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await i18n.changeLanguage("en");
});

afterEach(() => {
  act(() => { root.unmount(); });
  container.remove();
  vi.unstubAllGlobals();
});

function cardOf(label: string): string {
  const card = [...container.querySelectorAll("li")].find((item) => item.textContent.includes(label));
  return card?.textContent ?? "";
}

it("asks for a value under a field, and leaves the asking to a picker where one edits the input", () => {
  const inputs = [missing("notes", [TEXT], false), missing("guide", [ITEM_VERSION], true), missing("decided", [RESULT], false)];
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs, stepName: (key: string) => key, values: {}, onChange: () => undefined, pickItemsIn: "fictional-project", pickResultsIn: "fictional-project" }));
  });
  const asked = i18n.t("threads.plan.sources.missing");

  expect(cardOf("notes")).toContain(asked);
  expect(cardOf("guide")).toContain("picker");
  expect(cardOf("guide")).not.toContain(asked);
  expect(cardOf("decided")).toContain("result picker");
  expect(cardOf("decided")).not.toContain(asked);
});
