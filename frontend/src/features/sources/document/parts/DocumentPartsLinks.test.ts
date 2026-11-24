// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../../i18n";
import DocumentParts from "./DocumentParts";

vi.mock("../../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: unknown }) => children }));
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
  vi.stubGlobal("requestAnimationFrame", (step: FrameRequestCallback) => { step(0); return 0; });
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(function (this: Range) {
    const width = (this.endOffset - this.startOffset) * 10;
    return (width > 0 ? [{ left: this.startOffset * 10, right: this.endOffset * 10, top: 0, bottom: 16, width, height: 16 }] : []) as unknown as DOMRectList;
  });
  Element.prototype.scrollIntoView = vi.fn();
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

const text = "Ada asks in Utopia.";
const document = {
  ref: { documentId: "fictional-letter", version: "v1" }, metadata: {}, fullText: text,
  segments: [{ segmentPath: "head", segmentType: "head", text, start: 0, end: text.length }],
};
const annotations = {
  annotations: [{ index: 0, annotation: { label: "Place", quote: "Utopia", start: 12, end: 18, note: "", segment: "fictional-letter@v1#head" } }],
  labelNames: new Map<string, string>(),
  labelOptions: [],
};

// Spec: document-view.md §1 and the package contract (marks and what stands beside the text are linked both ways): a
// span's words in the list beside the text and its mark lead to each other, by keyboard too, the address keeping it.
it("leads from a span in the list to its mark, keyboard focus included, and from the mark back to the list", async () => {
  await i18n.changeLanguage("en");
  const onChooseSpan = vi.fn();
  const host = window.document.createElement("div");
  window.document.body.append(host);
  const root = createRoot(host);
  const show = async (chosenSpan: string | null) => {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(DocumentParts, { document, annotations, evidence: null, askInProject: undefined, annotationsBeside: true, chosenSpan, onChooseSpan })));
      await Promise.resolve();
    });
  };
  try {
    await show(null);
    const entry = host.querySelector<HTMLButtonElement>("ul button[data-span='0']");
    await act(async () => { entry?.click(); await Promise.resolve(); });
    expect(onChooseSpan).toHaveBeenLastCalledWith("0");
    const mark = host.querySelector<HTMLButtonElement>("button.app-mark[data-annotation-id='0']");
    expect(mark?.getAttribute("aria-label")).toBe("Place: Utopia");
    expect(window.document.activeElement).toBe(mark);
    await show("0");
    expect(mark?.getAttribute("aria-pressed")).toBe("true");
    expect(host.querySelector("ul button[data-span='0']")?.getAttribute("aria-pressed")).toBe("true");
    onChooseSpan.mockClear();
    await act(async () => { mark?.click(); await Promise.resolve(); });
    expect(onChooseSpan).toHaveBeenLastCalledWith("0");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    host.remove();
  }
});
