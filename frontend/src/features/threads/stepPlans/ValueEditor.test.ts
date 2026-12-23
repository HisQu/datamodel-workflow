// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { literalType, processTerm } from "../../../api/content/processTerms";
import { OPEN_DOMAIN, type ValueDomain } from "../../../api/content/stepPlans";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import i18n from "../../../i18n";
import ValueEditor from "./ValueEditor";
import { CORE_PRESENTATIONS } from "../../../api/content/presentationFixtures";

/**
 * Spec: #230 (the orchestrator's brief of 25 Nov, and the review's P2-01). A value field takes
 * only what its input accepts: a whole number never forwards a fraction, nor text for the server to read, and
 * says why it refuses it; a tool parameter's bounds show, its declared values are picked, never typed, and a
 * structured value such as annotations is never a text box. Fictional data only.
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
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
});

function show(
  accepts: DataTypeRef[],
  domain: ValueDomain = OPEN_DOMAIN,
  value: unknown = null,
): ReturnType<typeof vi.fn> {
  const onChange = vi.fn();
  act(() => {
    root.render(
      createElement(ValueEditor, {
        label: "Count",
        accepts,
        presentations: CORE_PRESENTATIONS,
        domain,
        value,
        onChange,
      }),
    );
  });
  return onChange;
}

/** Types `text` into the field as a person would, through React's own value tracker. */
function type(field: HTMLInputElement, text: string): void {
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, text);
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

it("forwards a whole number as a number, and refuses a fraction where it is typed, never rounding it", () => {
  const onChange = show([INTEGER]);
  const field = container.querySelector<HTMLInputElement>('input[type="number"]');
  if (field === null) throw new Error("no number field");
  type(field, "3");
  type(field, "2.5");
  type(field, "5.0000000000000001");
  expect(onChange.mock.calls.map(([given]: unknown[]) => given)).toEqual([3, null, null]);
  // The forwarded value is null, as the field's holder keeps it; the text stays in view with why.
  act(() => {
    root.render(
      createElement(ValueEditor, {
        label: "Count",
        accepts: [INTEGER],
        presentations: CORE_PRESENTATIONS,
        domain: OPEN_DOMAIN,
        value: null,
        onChange: () => undefined,
      }),
    );
  });
  expect(field.value).toBe("5.0000000000000001");
  expect(field.getAttribute("aria-invalid")).toBe("true");
  expect(container.textContent).toContain(i18n.t("threads.current.inputs.notNumber.integer"));
  // lets a decimal take a fraction.
  {
    const onChange = show([DECIMAL]);
    const field = container.querySelector<HTMLInputElement>('input[type="number"]');
    if (field === null) throw new Error("no number field");
    type(field, "2.5");
    expect(onChange).toHaveBeenCalledWith(2.5);
  }
});

it("shows a whole number's declared bounds, and the field holds them", () => {
  show([INTEGER], { minimum: 1, maximum: 100, choices: [] }, 5);
  const field = container.querySelector<HTMLInputElement>('input[type="number"]');
  expect([field?.min, field?.max, field?.step]).toEqual(["1", "100", "1"]);
  expect(container.textContent).toContain(
    i18n.t("threads.current.inputs.limits.between", { minimum: 1, maximum: 100 }),
  );
});

it("offers a parameter's declared values to pick, with no field to type one", () => {
  const onChange = show(
    [TEXT],
    { minimum: null, maximum: null, choices: ["mean_pooling", "subentry_selection"] },
    "mean_pooling",
  );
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

it("keeps one line for a single value with no view, as a memory's ID, which module B judges (Sol r3 M1)", () => {
  const memory = processTerm("Memory");
  act(() => {
    root.render(
      createElement(ValueEditor, {
        label: "Memory",
        accepts: [{ type: memory, many: false, segmentType: null, holds: [] }],
        // Module B names no view for it.
        presentations: [{ type: memory, edit: null, pick: null, inspect: null }],
        value: "memory-fictional-1",
        onChange: vi.fn(),
      }),
    );
  });
  expect(container.querySelector("textarea")?.value).toBe("memory-fictional-1");
});
