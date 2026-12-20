// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { literalType, type LiteralTypeName } from "../../../api/content/processTerms";
import type { TypeLineage } from "../../../api/content/typeLineage";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import ValueEditor from "../../threads/stepPlans/ValueEditor";

/**
 * Plain values in dmw-process 3.0.0 are XML Schema datatypes (V2, V15). A person still gets the
 * control the value needs (AR-05): yes or no is a checkbox, a whole number and a number are
 * number fields, text a text field. Lineages are as the server gives them (`TypeModel.lineage`):
 * `xsd:integer` extends `xsd:decimal`, as XML Schema derives it.
 */

const INTEGER = literalType("integer");
const DECIMAL = literalType("decimal");
const LINEAGES: readonly TypeLineage[] = [
  {
    type: literalType("boolean"),
    base: literalType("boolean"),
    classes: [{ iri: literalType("boolean"), extends: [] }],
  },
  { type: literalType("string"), base: literalType("string"), classes: [{ iri: literalType("string"), extends: [] }] },
  { type: DECIMAL, base: DECIMAL, classes: [{ iri: DECIMAL, extends: [] }] },
  {
    type: INTEGER,
    base: INTEGER,
    classes: [
      { iri: INTEGER, extends: [DECIMAL] },
      { iri: DECIMAL, extends: [] },
    ],
  },
];
const ref = (name: LiteralTypeName): DataTypeRef => ({
  type: literalType(name),
  many: false,
  segmentType: null,
  holds: [],
});

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
});

function field(
  name: LiteralTypeName,
  value: unknown,
  onChange: (value: string | number | boolean | null) => void = () => undefined,
): HTMLInputElement {
  act(() => {
    root.render(
      createElement(ValueEditor, { label: "Value", accepts: [ref(name)], lineages: LINEAGES, value, onChange }),
    );
  });
  const input = container.querySelector("input");
  if (input === null) throw new Error("No field");
  return input;
}

function typeInto(input: HTMLInputElement, text: string): void {
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, text);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

describe("controls for plain values (AR-05)", () => {
  it("asks yes or no with a checkbox", () => {
    const onChange = vi.fn();
    const input = field("boolean", true, onChange);
    expect(input.type).toBe("checkbox");
    expect(input.checked).toBe(true);
    act(() => {
      input.click();
    });
    expect(onChange).toHaveBeenCalledExactlyOnceWith(false);
  });

  it("enters a number in a number field and takes a whole number there", () => {
    const onChange = vi.fn();
    const input = field("decimal", 2025, onChange);
    expect(input.type).toBe("number");
    expect(input.value).toBe("2025");
    typeInto(input, "7");
    expect(onChange).toHaveBeenLastCalledWith(7);
    // enters a whole number in a number field that steps by one.
    {
      const input = field("integer", 3);
      expect(input.type).toBe("number");
      expect(input.step).toBe("1");
    }
  });

  // Johannes, 19 Nov: a text input that takes sentences is not a small one-line field (IM-THREAD, Inputs).
  it("enters text in a text area that takes sentences and keeps their line breaks", () => {
    const onChange = vi.fn();
    act(() => {
      root.render(
        createElement(ValueEditor, {
          label: "Forschungsanliegen",
          accepts: [ref("string")],
          lineages: LINEAGES,
          value: "",
          onChange,
        }),
      );
    });
    // Whatever control holds it, typed as a browser types into it: a one-line field drops the line break.
    const field = container.querySelector<HTMLInputElement | HTMLTextAreaElement>('[aria-label="Forschungsanliegen"]');
    if (field === null) throw new Error("No field for Forschungsanliegen");
    act(() => {
      Object.getOwnPropertyDescriptor(Object.getPrototypeOf(field), "value")?.set?.call(
        field,
        "Erster Satz.\nZweiter Satz.",
      );
      field.dispatchEvent(new Event("input", { bubbles: true }));
    });
    expect(onChange).toHaveBeenLastCalledWith("Erster Satz.\nZweiter Satz.");
    expect(field.tagName).toBe("TEXTAREA");
  });
});
