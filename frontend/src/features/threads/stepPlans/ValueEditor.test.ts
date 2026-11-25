// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { literalType, processTerm } from "../../../api/content/processTerms";
import { OPEN_DOMAIN, type ValueDomain } from "../../../api/content/stepPlans";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import i18n from "../../../i18n";
import ValueEditor from "./ValueEditor";

/**
 * Spec: #230 (made provisionally; the orchestrator's brief of 25 Nov). A value field takes only what its input
 * accepts: a whole number never forwards a fraction, a tool parameter's bounds show, its declared values are
 * picked, never typed, and a structured value such as annotations is never a text box. Fictional data only.
 */

const INTEGER: DataTypeRef = { type: literalType("integer"), many: false, segmentType: null, holds: [] };
const DECIMAL: DataTypeRef = { type: literalType("decimal"), many: false, segmentType: null, holds: [] };
const TEXT: DataTypeRef = { type: literalType("string"), many: false, segmentType: null, holds: [] };
const ANNOTATIONS: DataTypeRef = { type: processTerm("Annotation"), many: true, segmentType: null, holds: [] };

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

function show(accepts: DataTypeRef[], domain: ValueDomain = OPEN_DOMAIN, value: unknown = null): ReturnType<typeof vi.fn> {
  const onChange = vi.fn();
  act(() => { root.render(createElement(ValueEditor, { label: "Count", accepts, domain, value, onChange })); });
  return onChange;
}

/** Types `text` into the field as a person would, through React's own value tracker. */
function type(field: HTMLInputElement, text: string): void {
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, text);
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

it("forwards a whole number as a number and a fraction as typed, which the server refuses, never rounded", () => {
  const onChange = show([INTEGER]);
  const field = container.querySelector<HTMLInputElement>('input[type="number"]');
  if (field === null) throw new Error("no number field");
  type(field, "3");
  type(field, "2.5");
  expect(onChange.mock.calls.map(([given]: unknown[]) => given)).toEqual([3, "2.5"]);
});

it("lets a decimal take a fraction", () => {
  const onChange = show([DECIMAL]);
  const field = container.querySelector<HTMLInputElement>('input[type="number"]');
  if (field === null) throw new Error("no number field");
  type(field, "2.5");
  expect(onChange).toHaveBeenCalledWith(2.5);
});

it("shows a whole number's declared bounds, and the field holds them", () => {
  show([INTEGER], { minimum: 1, maximum: 100, choices: [] }, 5);
  const field = container.querySelector<HTMLInputElement>('input[type="number"]');
  expect([field?.min, field?.max, field?.step]).toEqual(["1", "100", "1"]);
  expect(container.textContent).toContain(i18n.t("threads.current.inputs.limits.between", { minimum: 1, maximum: 100 }));
});

it("offers a parameter's declared values to pick, with no field to type one", () => {
  const onChange = show([TEXT], { minimum: null, maximum: null, choices: ["mean_pooling", "subentry_selection"] }, "mean_pooling");
  const select = container.querySelector("select");
  expect([...(select?.options ?? [])].map((option) => option.value)).toEqual(["mean_pooling", "subentry_selection"]);
  expect(container.querySelector("textarea")).toBeNull();
  act(() => {
    if (select === null) return;
    select.value = "subentry_selection";
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
  expect(onChange).toHaveBeenCalledWith("subentry_selection");
});

it("asks to pick while a value outside the declared ones is held, never showing it as picked", () => {
  show([TEXT], { minimum: null, maximum: null, choices: ["annotation", "modelling"] }, "prose typed earlier");
  const select = container.querySelector("select");
  expect(select?.value).toBe("");
  expect(select?.selectedOptions[0]?.textContent).toBe(i18n.t("threads.current.inputs.choose"));
});

it("gives a structured value such as annotations no text box: an earlier step's result fills it", () => {
  show([ANNOTATIONS]);
  expect(container.querySelector("textarea, input")).toBeNull();
  expect(container.textContent).toBe(i18n.t("threads.current.inputs.notTyped"));
});

it("gives no text box to one value whose base module B names as structured, and keeps a line for a type it knows nothing of", () => {
  const result = processTerm("ExtractionResult");
  act(() => {
    root.render(createElement(ValueEditor, { label: "Result", accepts: [{ type: result, many: false, segmentType: null, holds: [] }], lineages: [{ type: result, base: result, classes: [{ iri: result, extends: [] }] }], value: null, onChange: vi.fn() }));
  });
  expect(container.querySelector("textarea, input")).toBeNull();
  show([{ type: "https://example.org/fictional#Unknown", many: false, segmentType: null, holds: [] }]);
  expect(container.querySelector("textarea")).not.toBeNull();
});
