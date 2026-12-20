// @vitest-environment happy-dom
// Spec (the owner, 15 Dec: "Every comment that one makes on the text, wherethey mark unvollständigkeits or
// vollständigkeits errors these need to be possible to be marked where they belong and each of them pops up also the
// choice for the rror type"): a reader marks words, a small box offers a comment and the kind, and the comment is kept
// where the words lie in the document; a comment already made is drawn on its words, and shown there when chosen.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../../i18n";
import { createAnnotationLabelOptions } from "../../../annotation";
import DocumentParts, { type TextComments } from "./DocumentParts";

vi.mock("../../../../shell/workspace", () => ({
  WorkspaceLink: ({ children, route }: { children: string; route: string }) =>
    createElement("a", { href: route }, children),
}));

const head = "Head.";
const body = "Ortwin, cleric of Nirgendwo.";
const document = {
  ref: { documentId: "fictional-regest", version: "v1" },
  metadata: {},
  fullText: `${head} ${body}`,
  segments: [
    { segmentPath: "head", segmentType: "head", text: head, start: 0, end: 5 },
    { segmentPath: "body", segmentType: "body", text: body, start: 6, end: 34 },
  ],
};
const annotations = {
  annotations: [
    {
      index: 0,
      annotation: {
        label: "Person",
        quote: "Ortwin",
        start: 6,
        end: 12,
        note: "",
        segment: "fictional-regest@v1#body",
      },
    },
  ],
  labelNames: new Map<string, string>(),
  labelOptions: [],
};

const scrolled = vi.fn();
let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("requestAnimationFrame", (step: FrameRequestCallback) => {
    step(0);
    return 0;
  });
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(function (this: Range) {
    const width = (this.endOffset - this.startOffset) * 10;
    return (width > 0
      ? [{ left: this.startOffset * 10, right: this.endOffset * 10, top: 0, bottom: 16, width, height: 16 }]
      : []) as unknown as DOMRectList;
  });
  Element.prototype.scrollIntoView = scrolled;
  await i18n.changeLanguage("en");
  host = window.document.createElement("div");
  window.document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

async function show(comments: TextComments): Promise<void> {
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(DocumentParts, { document, annotations, evidence: null, askInProject: undefined, comments }),
      ),
    );
    await Promise.resolve();
  });
}

async function select(quote: string): Promise<void> {
  const node = [...host.querySelectorAll("[data-annotation-source='true']")]
    .flatMap((element) => [...element.childNodes])
    .find((child) => child.textContent?.includes(quote) === true);
  if (node === undefined) throw new Error(`no text ${quote}`);
  const start = node.textContent?.indexOf(quote) ?? 0;
  const range = window.document.createRange();
  range.setStart(node, start);
  range.setEnd(node, start + quote.length);
  window.getSelection()?.removeAllRanges();
  window.getSelection()?.addRange(range);
  await act(async () => {
    node.parentElement?.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
    await Promise.resolve();
  });
}

it("comments on marked words with a kind, in the document's offsets, and draws and shows a comment on its words", async () => {
  const onAdd = vi.fn();
  const kinds = {
    labelNames: new Map([
      ["o1", "O1 entity"],
      ["o4", "O4 value"],
    ]),
    labelOptions: createAnnotationLabelOptions(["o1", "o4"]),
  };
  const made = {
    index: 0,
    annotation: { label: "o1", quote: "Nirgendwo", start: 24, end: 33, note: "The diocese is missing.", segment: "" },
  };
  const layer = {
    comments: [made],
    kinds,
    chosen: null,
    kindLabel: "Kind",
    noteLabel: "Comment",
    addLabel: "Add the comment",
    onAdd,
  };
  await show(layer);

  const drawn = host.querySelector("[data-annotation-id='comment:0']");
  expect(drawn?.textContent).toBe("O1 entity");
  expect(host.querySelector("select"), "no box before words are marked").toBeNull();

  await select("cleric");
  const kind = host.querySelector<HTMLSelectElement>("select[aria-label='Kind']");
  expect(
    [...(kind?.options ?? [])].map((option) => option.textContent),
    "the box offers the kinds alone",
  ).toEqual(["O1 entity", "O4 value"]);
  await act(async () => {
    if (kind !== null) {
      kind.value = "o4";
      kind.dispatchEvent(new Event("change", { bubbles: true }));
    }
    await Promise.resolve();
  });
  const note = host.querySelector<HTMLTextAreaElement>("textarea[aria-label='Comment']");
  await act(async () => {
    if (note !== null) {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(
        note,
        "His office is not recorded.",
      );
      note.dispatchEvent(new Event("input", { bubbles: true }));
    }
    await Promise.resolve();
  });
  await act(async () => {
    [...host.querySelectorAll("button")].find((button) => button.textContent === "Add the comment")?.click();
    await Promise.resolve();
  });
  expect(onAdd).toHaveBeenCalledWith({
    start: 14,
    end: 20,
    quote: "cleric",
    kind: "o4",
    note: "His office is not recorded.",
  });

  await show({ ...layer, chosen: 0 });
  expect(host.querySelector("[data-annotation-id='comment:0']")?.className).toContain("app-mark-highlighted");
  expect(scrolled).toHaveBeenCalled();
});
