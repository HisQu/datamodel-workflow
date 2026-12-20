// @vitest-environment happy-dom
import { withWorkspace } from "../../shell/workspace/workspaceTestFixture";
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AnnotationSet } from "../../api/threads/liveMessages";
import AnnotationSetView from "./AnnotationSetView";
import { NO_ANSWER_PROBLEMS, type AnswerProblems } from "./annotationEditing";
import { useAnnotationSetEditing, type AnnotationSetEditing } from "./useAnnotationSetEditing";

// Fictional text. "𝔄" is one code point but two UTF-16 units: the server counts code points.
const head = "𝔄 Ada Curator";
const petition = "cler. Valdorien. dioc.";
const headLength = Array.from(head).length;
const sourceDocument = {
  fullText: `${head}\n${petition}`,
  segments: [
    { segmentPath: "head", segmentType: "head", text: head, start: 0, end: headLength },
    {
      segmentPath: "petition.1",
      segmentType: "petition",
      text: petition,
      start: headLength + 1,
      end: headLength + 1 + petition.length,
    },
  ],
};

vi.mock("../sources/document/useSourceDocument", () => ({
  useSourceDocument: () => ({
    state: { status: "loaded", value: sourceDocument },
    reload: () => undefined,
    refresh: () => undefined,
  }),
}));
vi.mock("../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: () =>
    Promise.resolve({
      name: "Labels",
      content: {
        kind: "label_list",
        definition: {
          labels: [
            { key: "person", name: "Person", examples: [] },
            { key: "place", name: "Ort", examples: [] },
          ],
        },
      },
    }),
}));
vi.mock("../sources/document/DocumentVersionName", () => ({ default: () => "the document" }));
// A pinned reference names its item and, unless told not to, its short version (AU-8).
vi.mock("../items/ItemReferenceName", () => ({
  default: ({ showVersion = true }: { showVersion?: boolean }) => (showVersion ? "the labels @a1b2c3" : "the labels"),
}));

const reviewed: AnnotationSet = {
  output_kind: "annotations",
  document: "doc@v1",
  label_list: "labels@v1",
  annotations: [
    { segment: "doc@v1#head", start: 2, end: 13, quote: "Ada Curator", label: "person", note: "petitioner" },
    {
      segment: "doc@v1#petition.1",
      start: headLength + 7,
      end: headLength + 17,
      quote: "Valdorien.",
      label: "place",
      note: "seat of the diocese",
    },
  ],
};

let host: HTMLDivElement;
let root: Root;
let latest: AnnotationSetEditing | null = null;
const onEdit = vi.fn();

function Review({ problems }: { problems: AnswerProblems }) {
  const review = useAnnotationSetEditing(reviewed, onEdit);
  useEffect(() => {
    latest = review;
  });
  return review === null
    ? null
    : createElement(AnnotationSetView, { output: review.edited, editing: review.editor, problems });
}

async function render(problems: AnswerProblems = NO_ANSWER_PROBLEMS) {
  await act(async () => {
    root.render(withWorkspace(createElement(MemoryRouter, null, createElement(Review, { problems }))));
    await Promise.resolve();
  });
}

async function run(action: () => void) {
  await act(async () => {
    action();
    await Promise.resolve();
  });
}

function edited(): AnnotationSet {
  if (latest === null) throw new Error("Nothing reviewed");
  return latest.edited;
}

/** Select `quote` in the shown text of the segment that holds it, as a mouse would. */
async function selectText(quote: string) {
  const node = [...host.querySelectorAll("[data-annotation-source='true']")]
    .flatMap((element) => [...element.childNodes])
    .find((child) => child.textContent?.includes(quote) === true);
  if (node === undefined) throw new Error(`Missing text ${quote}`);
  const start = node.textContent?.indexOf(quote) ?? 0;
  const range = document.createRange();
  range.setStart(node, start);
  range.setEnd(node, start + quote.length);
  window.getSelection()?.removeAllRanges();
  window.getSelection()?.addRange(range);
  await run(() => {
    node.parentElement?.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
  });
}

function button(name: string): HTMLButtonElement {
  const found = [...host.querySelectorAll("button")].find(
    (candidate) => candidate.getAttribute("aria-label") === name || candidate.textContent === name,
  );
  if (found === undefined) throw new Error(`Missing button ${name}`);
  return found;
}

async function chooseLabel(label: string) {
  const select = host.querySelector("select");
  if (select === null) throw new Error("Missing label select");
  await run(() => {
    select.value = label;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
}

beforeEach(() => {
  // P3: these edit journeys use the measured shared renderer, with fictional single-line metrics.
  vi.spyOn(Range.prototype, "getClientRects").mockImplementation(function (this: Range) {
    const width = (this.endOffset - this.startOffset) * 10;
    return (width > 0
      ? [{ left: 0, right: width, top: 0, bottom: 16, width, height: 16 }]
      : []) as unknown as DOMRectList;
  });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  latest = null;
  onEdit.mockClear();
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

describe("reviewing an annotation set in the span editor", () => {
  it("adds, relabels and removes spans; the edited set is in the server's offsets and keeps the agent's notes", async () => {
    await render();
    await run(() => undefined); // the label list loads
    expect(latest?.changed).toBe(false);

    // Add: select text after the astral character and choose a label.
    await selectText("Curator");
    await chooseLabel("person");
    await run(() => {
      button("threads.output.annotationAdd").click();
    });
    // The new span is selected: relabel it at once.
    await chooseLabel("place");
    // Remove the agent's span in the petition.
    await run(() => {
      button("Ort: Valdorien.").click();
    });
    await run(() => {
      button("threads.output.annotationDelete").click();
    });

    expect(edited().annotations).toEqual([
      reviewed.annotations[0],
      { segment: "doc@v1#head", start: 6, end: 13, quote: "Curator", label: "place", note: "" },
    ]);
    expect(edited().document).toBe(reviewed.document);
    expect(edited().label_list).toBe(reviewed.label_list);
    expect(latest?.changed).toBe(true);
    // Each edit tells the answer form, which forgets an earlier refusal.
    expect(onEdit).toHaveBeenCalledTimes(3);
  });

  it("drops every edit on Discard, back to the reviewed set (F96)", async () => {
    await render();
    await run(() => undefined);
    await run(() => {
      button("Ort: Valdorien.").click();
    });
    await run(() => {
      button("threads.output.annotationDelete").click();
    });
    expect(latest?.changed).toBe(true);
    await run(() => {
      latest?.discard();
    });
    expect(edited()).toEqual(reviewed);
    expect(latest?.changed).toBe(false);
  });

  it("shows the server's reasons on the span they concern", async () => {
    const reason = "The quote does not occur at the supplied offsets in the segment.";
    await render({ byIndex: new Map([[1, [reason]]]), general: ["At most 50 annotations."] });
    const items = [...host.querySelectorAll("li")].filter((item) => item.textContent.includes(reason));
    expect(items.map((item) => item.querySelector("q")?.textContent)).toEqual(["Valdorien."]);
    expect(host.textContent).toContain("At most 50 annotations.");
  });

  // Spec: #209 5.2, IM-DOCUMENTS (no empty content): a part without text, such as an entry's heading part, draws nothing.
  it("draws no box for a part without text", async () => {
    const empty = { segmentPath: "subentry.1", segmentType: "subentry", text: "", start: headLength, end: headLength };
    sourceDocument.segments.splice(1, 0, empty);
    try {
      await render();
      // Each drawn part is named by its link; the empty one is neither named nor framed.
      expect(host.querySelectorAll("h4 a")).toHaveLength(2);
      expect(host.textContent).toContain("Valdorien.");
    } finally {
      sourceDocument.segments.splice(1, 1);
    }
  });
});

// Spec: usability round 4 (4 Nov), P1, IM-RULES readable versions ("semantic versioning, labels and useful names replace
// hashes"): the annotations' line names the label list by its name, which carries its release, without a hash. Last in
// this file: it loads the app's texts, which the tests above read as their keys.
it("names the label list without a hash", async () => {
  const { default: i18n } = await import("../../i18n");
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  root = createRoot(host);
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  try {
    await act(async () => {
      root.render(
        withWorkspace(createElement(MemoryRouter, null, createElement(AnnotationSetView, { output: reviewed }))),
      );
      await Promise.resolve();
    });
    const line = host.querySelector("p")?.textContent ?? "";
    expect(line).toContain("with labels from the labels");
    // #239: the line names the document and the label list once; no fold repeats them as raw references (P-F); their
    // exact references are only copied.
    const visible = host.cloneNode(true) as HTMLElement;
    visible.querySelectorAll("[data-copy-value]").forEach((value) => {
      value.remove();
    });
    expect(visible.textContent).not.toContain("@a1b2c3");
    expect(host.querySelector("details")).toBeNull();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
  }
});
