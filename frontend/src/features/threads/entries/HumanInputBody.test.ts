// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AnnotationSet, HumanInputPayload } from "../../../api/threads/liveMessages";
import { HumanInputBody } from "./HumanStepEntries";

// Fictional text and annotations.
const head = "Ada Curator of Quellmar";
const sourceDocument = { fullText: head, segments: [{ segmentPath: "head", segmentType: "head", text: head, start: 0, end: head.length }] };

vi.mock("../../sources/document/useSourceDocument", () => ({
  useSourceDocument: () => ({ state: { status: "loaded", value: sourceDocument }, reload: () => undefined, refresh: () => undefined }),
}));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: () => Promise.resolve({
    name: "Labels",
    content: { kind: "label_list", definition: { labels: [{ key: "person", name: "Person" }, { key: "place", name: "Ort" }] } },
  }),
}));
vi.mock("../../sources/document/DocumentVersionName", () => ({ default: () => "the document" }));
vi.mock("../../items/ItemReferenceName", () => ({ default: () => "the labels" }));

const reviewed: AnnotationSet = {
  output_kind: "annotations",
  document: "doc@v1",
  label_list: "labels@v1",
  annotations: [
    { segment: "doc@v1#head", start: 0, end: 11, quote: "Ada Curator", label: "person", note: "petitioner" },
    { segment: "doc@v1#head", start: 15, end: 23, quote: "Quellmar", label: "place", note: "" },
  ],
};

const answer = (result: AnnotationSet): HumanInputPayload => ({ kind: "human_input", answers_entry: 13, comment: null, choice: null, result });

let host: HTMLDivElement;
let root: Root;

async function render(payload: HumanInputPayload, withReviewed = true) {
  await act(async () => {
    root.render(withWorkspace(createElement(MemoryRouter, null, createElement(HumanInputBody, { payload, reviewed: withReviewed ? reviewed : undefined }))));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); }); // the label list loads
}

/** What the answer shows: its note on the result, and each span as label and quote. */
function shown() {
  return {
    note: host.querySelector("p")?.textContent ?? "",
    open: host.querySelector("details")?.open ?? null,
    spans: [...host.querySelectorAll("ul[aria-label] li")].map((item) => item.querySelector("q")?.textContent),
  };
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

describe("an answer to an annotation review", () => {
  it("shows a kept set as confirmed, folded, with every span", async () => {
    await render(answer(reviewed));
    const { note, open, spans } = shown();
    expect(note).toContain("threads.humanStep.confirmedResult");
    expect({ open, spans }).toEqual({ open: false, spans: ["Ada Curator", "Quellmar"] });
  });

  it("shows a set with a removed span as edited, open, without that span", async () => {
    await render(answer({ ...reviewed, annotations: reviewed.annotations.slice(0, 1) }));
    const { note, open, spans } = shown();
    expect(note).toContain("threads.humanStep.editedResult");
    expect({ open, spans }).toEqual({ open: true, spans: ["Ada Curator"] });
  });

  it("still shows the sent set when the request is not loaded, without judging it", async () => {
    await render(answer({ ...reviewed, annotations: reviewed.annotations.slice(0, 1) }), false);
    const { note, open, spans } = shown();
    expect(note).toContain("threads.humanStep.sentResult");
    expect({ open, spans }).toEqual({ open: true, spans: ["Ada Curator"] });
  });
});
