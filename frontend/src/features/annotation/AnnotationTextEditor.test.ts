// @vitest-environment happy-dom
import { act, createElement, type ComponentProps } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import AnnotationTextEditor from "./AnnotationTextEditor";
import { createAnnotationLabelOptions } from "./annotationLabels";

// Fictional text and labels.
const text = "Ada Curator of Valdoria";
const entities = [
  { id: "0", type: "person", value: "Ada Curator", start: 0, end: 11, note: "petitioner" },
  { id: "1", type: "place", value: "Valdoria", start: 15, end: 23 },
];
const labelNames = new Map([["person", "Person"], ["place", "Ort"]]);
let host: HTMLDivElement;
let root: Root;

async function render(props: Partial<ComponentProps<typeof AnnotationTextEditor>>) {
  await act(async () => {
    root.render(createElement(AnnotationTextEditor, {
      text, entities, labelNames, selectLabel: "Label", addLabel: "Add", deleteLabel: "Delete", annotationListLabel: "Annotations", ...props,
    }));
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  host.remove();
  vi.unstubAllGlobals();
});

describe("the span editor", () => {
  it("is read-only by default: no controls, spans read as label and quote", async () => {
    await render({});
    expect(host.querySelectorAll("button, select")).toHaveLength(0);
    expect(host.querySelector("ul[aria-label='Annotations']")?.textContent).toBe("Person: Ada Curator (petitioner)Ort: Valdoria");
    expect([...host.querySelectorAll("[aria-hidden='true']")].length).toBeGreaterThan(0);
  });

  it("in edit mode, changes the label of the selected annotation by its readable name", async () => {
    const onUpdateAnnotationType = vi.fn();
    await render({ editable: true, selectedId: "0", labelOptions: createAnnotationLabelOptions(["person", "place"]), onUpdateAnnotationType });
    const select = host.querySelector("select");
    expect([...(select?.options ?? [])].map((option) => option.textContent)).toEqual(["Person", "Ort"]);
    await act(async () => {
      if (select === null) throw new Error("Missing select");
      select.value = "place";
      select.dispatchEvent(new Event("change", { bubbles: true }));
      await Promise.resolve();
    });
    expect(onUpdateAnnotationType).toHaveBeenCalledWith("0", "place");
  });
});
