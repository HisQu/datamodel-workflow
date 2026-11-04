// @vitest-environment happy-dom
import { act, createElement, type ComponentProps } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import AnnotationTextEditor from "./AnnotationTextEditor";
import { createAnnotationLabelOptions } from "./annotationLabels";

// Fictional text and labels.
const text = "Ada Curator of Sonstwo";
const entities = [
  { id: "0", type: "person", value: "Ada Curator", start: 0, end: 11, note: "petitioner" },
  { id: "1", type: "place", value: "Sonstwo", start: 15, end: 22 },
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
  it("is read-only by default: no edit controls, spans read as label and quote in text order", async () => {
    await render({ entities: [...entities].reverse() });
    expect(host.querySelectorAll("select, [data-annotation-control]")).toHaveLength(0);
    const items = [...host.querySelectorAll("ul[aria-label='Annotations'] li")];
    expect(items.map((item) => item.textContent)).toEqual(["Person: Ada Curator petitioner", "Ort: Sonstwo"]);
    // A span with a note shows under the text; one without is there for screen readers only.
    expect(items.map((item) => item.classList.contains("sr-only"))).toEqual([false, true]);
  });

  it("shows a note when its span's label tag is focused, and only noted tags take focus", async () => {
    await render({});
    const tags = [...host.querySelectorAll("button")];
    expect(tags.map((tag) => tag.getAttribute("aria-label"))).toEqual(["Person: Ada Curator"]);
    const tag = tags[0];
    if (tag === undefined) throw new Error("Missing label tag");
    expect(document.getElementById(tag.getAttribute("aria-describedby") ?? "")?.textContent).toBe("petitioner");
    await act(async () => { tag.focus(); await Promise.resolve(); });
    expect(document.body.querySelector(".app-anchored-tooltip")?.textContent).toBe("Person: Ada Curatorpetitioner");
    await act(async () => { tag.blur(); await Promise.resolve(); });
    expect(document.body.querySelector(".app-anchored-tooltip")).toBeNull();
  });

  it("shows the spans under the pointer with their notes", async () => {
    await render({});
    const word = [...host.querySelectorAll("[data-annotation-source='true']")].find((node) => node.textContent.startsWith("Ada"));
    if (word === undefined) throw new Error("Missing annotated text");
    await act(async () => { word.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })); await Promise.resolve(); });
    expect(document.body.querySelector(".app-anchored-tooltip")?.textContent).toBe("Person: Ada Curatorpetitioner");
  });

  it("shortens a numbered label to its number where the words are short, and names it whole on hover", async () => {
    // Spec: usability round 5 (4 Nov), P3: "The short form keeps the kind's initials and drops the number … the two
    // '#BV' chips can't be told apart between #9 and #12. Shorten to the number ('#9')"; the hover hint names it whole.
    const valuation = "#9 benefice valuation";
    await render({ text: "8 m. arg.", entities: [{ id: "9", type: valuation, value: "8 m.", start: 0, end: 4 }], labelNames: new Map([[valuation, valuation]]) });
    const tag = host.querySelector("span.select-none");
    expect(tag?.textContent).toBe("#9");
    await act(async () => { tag?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })); await Promise.resolve(); });
    expect(document.body.querySelector(".app-anchored-tooltip")?.textContent).toBe("#9 benefice valuation: 8 m.");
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
