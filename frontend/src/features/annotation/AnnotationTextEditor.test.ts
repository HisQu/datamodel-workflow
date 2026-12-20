// @vitest-environment happy-dom
import { act, createElement, type ComponentProps } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import AnnotationTextEditor from "./AnnotationTextEditor";
import { sourceWords } from "./annotationLabelLayout";
import { createAnnotationLabelOptions } from "./annotationLabels";

// Fictional text and labels.
const text = "Ada Curator of Sonstwo";
const entities = [
  { id: "0", type: "person", value: "Ada Curator", start: 0, end: 11, note: "petitioner" },
  { id: "1", type: "place", value: "Sonstwo", start: 15, end: 22 },
];
const labelNames = new Map([
  ["person", "Person"],
  ["place", "Ort"],
]);
let host: HTMLDivElement;
let root: Root;
let columns = 14;
let resize: () => void;

async function render(props: Partial<ComponentProps<typeof AnnotationTextEditor>>) {
  await act(async () => {
    root.render(
      createElement(AnnotationTextEditor, {
        text,
        entities,
        labelNames,
        selectLabel: "Label",
        addLabel: "Add",
        deleteLabel: "Delete",
        annotationListLabel: "Annotations",
        ...props,
      }),
    );
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  host.style.lineHeight = "32px";
  document.body.append(host);
  root = createRoot(host);
  columns = 14;
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(() => columns * 10);
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(callback: () => void) {
        resize = callback;
      }
      observe() {}
      disconnect() {}
    },
  );
  // Independent fictional font: each character is 10px wide, lines are 32px apart.
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(function (this: Range) {
    const words = [...host.querySelectorAll("[data-annotation-source]")];
    const index = words.findIndex((word) => word.firstChild === this.startContainer);
    const offset = words.slice(0, index).reduce((sum, word) => sum + word.textContent.length, 0);
    const rects = [];
    for (let at = offset + this.startOffset; at < offset + this.endOffset;) {
      const end = Math.min(offset + this.endOffset, (Math.floor(at / columns) + 1) * columns);
      // Lines are as far apart as the text block's line spacing, which reserves the lanes' room.
      const lineHeight = Number.parseFloat(words[index]?.parentElement?.style.lineHeight ?? "") || 32;
      rects.push({
        left: (at % columns) * 10,
        right: ((at % columns) + end - at) * 10,
        top: Math.floor(at / columns) * lineHeight,
        bottom: Math.floor(at / columns) * lineHeight + 16,
        width: (end - at) * 10,
        height: 16,
      });
      at = end;
    }
    return rects as unknown as DOMRectList;
  });
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the span editor", () => {
  it("quotes words across source pieces but excludes statement cards and other parts", async () => {
    // Spec: reading rounds collect what the source says that no statement covers (9 Dec).
    await render({ entities: [] });
    const pieces = host.querySelectorAll("[data-annotation-source]");
    const first = pieces[0]?.firstChild;
    const last = pieces[pieces.length - 1]?.firstChild;
    if (!first || !last || first === last) throw new Error("Expected several source pieces");
    const card = document.createTextNode("A statement");
    const next = document.createElement("section");
    next.append(host.cloneNode(true));
    host.append(card, next);
    const range = document.createRange();
    range.setStartBefore(pieces.item(0));
    range.setEndAfter(pieces.item(pieces.length - 1));
    expect(sourceWords(range)).toBe(text);
    range.setStart(first, 1);
    range.setEnd(last, last.textContent?.length ?? 0);
    expect(sourceWords(range)).toBe(text.slice(1));
    range.setEnd(card, 4);
    expect(sourceWords(range)).toBe("");
    range.setStart(card, 0);
    expect(sourceWords(range)).toBe("");
    const other = next.querySelector("[data-annotation-source]")?.firstChild;
    if (!other) throw new Error("Expected another part");
    range.setStart(first, 0);
    range.setEnd(other, 1);
    expect(sourceWords(range)).toBe("");
  });

  it("names on each piece of evidence what its words support, whatever is highlighted", async () => {
    // Spec: #260 (Sol review R3): a chosen statement's words are found by what they support; a pointer's preview still
    // pending highlights other words, and those must not be the words brought into view.
    const evidence = {
      marks: [
        { key: "r#1", start: 0, end: 11 },
        { key: "r#2", start: 15, end: 22 },
      ],
      highlighted: new Set(["r#1"]),
      selected: new Set<string>(),
      onPoint: vi.fn(),
      onSelect: vi.fn(),
    };
    await render({ entities: [], evidence });
    // A piece of evidence may be drawn in several spans, as words wrap: together they are its words.
    const wordsOf = (key: string) =>
      [...host.querySelectorAll(`[data-evidence-keys~='${key}']`)].map((piece) => piece.textContent).join("");
    expect(wordsOf("r#2")).toBe("Sonstwo");
    expect(wordsOf("r#1")).toBe("Ada Curator");
  });

  it("keeps a numbered statement on every wrapped line and follows the same evidence by pointer and keyboard after resize", async () => {
    // Spec: P3: multiline anchored statements retain identity across resize; both inputs choose the same statement/text.
    const label = "#1 Petition";
    const evidence = {
      marks: [{ key: "r#1", start: 0, end: text.length, label }],
      highlighted: new Set(["r#1"]),
      selected: new Set(["r#1"]),
      onPoint: vi.fn(),
      onSelect: vi.fn(),
    };
    await render({
      entities: [{ id: "r#1", type: label, value: text, start: 0, end: text.length, unlisted: true }],
      evidence,
    });
    const bars = [...host.querySelectorAll<HTMLButtonElement>("button[aria-pressed]")];
    expect(bars.length).toBe(2);
    expect(bars.every((bar) => bar.textContent === label && bar.getAttribute("aria-pressed") === "true")).toBe(true);
    expect(host.querySelectorAll(".app-evidence-highlighted").length).toBeGreaterThan(0);
    await act(async () => {
      bars[0]?.click();
      await Promise.resolve();
    });
    expect(evidence.onSelect).toHaveBeenLastCalledWith(["r#1"]);
    await act(async () => {
      bars[1]?.focus();
      bars[1]?.click();
      await Promise.resolve();
    });
    expect(evidence.onPoint).toHaveBeenLastCalledWith(["r#1"]);
    expect(evidence.onSelect).toHaveBeenLastCalledWith(["r#1"]);
    columns = 8;
    await act(async () => {
      resize();
      await Promise.resolve();
    });
    const resized = [...host.querySelectorAll("button[aria-pressed]")];
    expect(resized.length).toBe(3);
    expect(resized.every((bar) => bar.textContent === label && bar.getAttribute("aria-pressed") === "true")).toBe(true);
    expect(document.activeElement).toBe(bars[1]);
    await act(async () => {
      resized[0]?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
      await Promise.resolve();
    });
    expect(evidence.onPoint).toHaveBeenLastCalledWith(["r#1"]);
    await act(async () => {
      host
        .querySelector("[data-evidence-at='0']")
        ?.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
      await Promise.resolve();
    });
    expect(evidence.onSelect).toHaveBeenLastCalledWith(["r#1"]);
    await act(async () => {
      (resized[2] as HTMLElement).focus();
      await Promise.resolve();
    });
    columns = 40;
    await act(async () => {
      resize();
      await Promise.resolve();
    });
    const surviving = host.querySelector("button[aria-pressed]");
    expect(host.querySelectorAll("button[aria-pressed]")).toHaveLength(1);
    expect(document.activeElement).toBe(surviving);
  });
  it("leaves room for bars between the internal lines of a long token in a narrow pane", async () => {
    // Spec: P3/S1: wrapping inside a word cannot put its bars over the next text line.
    columns = 8;
    const token = "FictionalArchiveIdentifier";
    const label = "#1 Identifier";
    await render({
      text: token,
      entities: [{ id: "long", type: label, value: token, start: 0, end: token.length, unlisted: true }],
      evidence: {
        marks: [{ key: "long", start: 0, end: token.length, label }],
        highlighted: new Set(),
        selected: new Set(),
        onPoint: vi.fn(),
        onSelect: vi.fn(),
      },
    });
    const source = host.querySelector("[data-annotation-source]");
    const range = document.createRange();
    range.selectNodeContents(source?.firstChild ?? document.createTextNode(""));
    const lines = [...range.getClientRects()];
    const bars = [...host.querySelectorAll<HTMLElement>("button[aria-pressed]")].sort(
      (a, b) => Number.parseFloat(a.style.top) - Number.parseFloat(b.style.top),
    );
    expect(bars).toHaveLength(4);
    for (let i = 0; i < lines.length - 1; i++) {
      // A mark's strip is 20 px high (`.app-mark`).
      expect(Number.parseFloat(bars[i]?.style.top ?? "NaN") + 20).toBeLessThanOrEqual(lines[i + 1]?.top ?? 0);
    }
  });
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
    await act(async () => {
      tag.focus();
      await Promise.resolve();
    });
    expect(document.body.querySelector(".app-anchored-tooltip")?.textContent).toBe("Person: Ada Curatorpetitioner");
    await act(async () => {
      tag.blur();
      await Promise.resolve();
    });
    expect(document.body.querySelector(".app-anchored-tooltip")).toBeNull();
    // shows the spans under the pointer with their notes.
    {
      await render({});
      const word = [...host.querySelectorAll("[data-annotation-source='true']")].find((node) =>
        node.textContent.startsWith("Ada"),
      );
      if (word === undefined) throw new Error("Missing annotated text");
      await act(async () => {
        word.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
        await Promise.resolve();
      });
      expect(document.body.querySelector(".app-anchored-tooltip")?.textContent).toBe("Person: Ada Curatorpetitioner");
    }
  });

  it("names a mark's kind whole on its chip, however short its words", async () => {
    // Spec: Daniel's viewer (orchestrator, 24 Nov): "a label wider than its words still shows whole, centred on the line".
    const valuation = "#9 benefice valuation";
    await render({
      text: "8 m. arg.",
      entities: [{ id: "9", type: valuation, value: "8 m.", start: 0, end: 4 }],
      labelNames: new Map([[valuation, valuation]]),
    });
    const mark = host.querySelector(".app-mark");
    expect(mark?.querySelector(".app-mark-chip")?.textContent).toBe(valuation);
    await act(async () => {
      mark?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
      await Promise.resolve();
    });
    expect(document.body.querySelector(".app-anchored-tooltip")?.textContent).toBe("#9 benefice valuation: 8 m.");
  });

  it("in edit mode, changes the label of the selected annotation by its readable name", async () => {
    const onUpdateAnnotationType = vi.fn();
    await render({
      editable: true,
      selectedId: "0",
      labelOptions: createAnnotationLabelOptions(["person", "place"]),
      onUpdateAnnotationType,
    });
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
