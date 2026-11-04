// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { AnnotationSet } from "../../api/threads/liveMessages";
import i18n from "../../i18n";
import AnnotationSetView from "./AnnotationSetView";

// Fictional text and labels; no real person, source or term.
const sourceDocument = { fullText: "Ada Curator", segments: [{ segmentPath: "head", segmentType: "head", text: "Ada Curator", start: 0, end: 11 }] };
vi.mock("../sources/document/useSourceDocument", () => ({
  useSourceDocument: () => ({ state: { status: "loaded", value: sourceDocument }, reload: () => undefined, refresh: () => undefined }),
}));
vi.mock("../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: () => Promise.resolve({ name: "Fictional labels (v1)", content: { kind: "label_list", definition: { labels: [{ key: "person", name: "Person" }] } } }),
}));
vi.mock("../sources/document/DocumentVersionName", () => ({ default: () => "the document" }));
// A pinned reference names its item and, unless told not to, its short version (AU-8).
vi.mock("../items/ItemReferenceName", () => ({ default: ({ showVersion = true }: { showVersion?: boolean }) => (showVersion ? "the labels @a1b2c3" : "the labels") }));

const shown: AnnotationSet = {
  output_kind: "annotations",
  document: "doc@v1",
  label_list: "labels@a1b2c3",
  annotations: [{ segment: "doc@v1#head", start: 0, end: 11, quote: "Ada Curator", label: "person", note: "" }],
};

// Spec: usability round 4 (4 Nov), P1, IM-RULES readable versions ("semantic versioning, labels and useful names replace
// hashes"): the annotations' line names the label list by its name, which carries its release, without a hash.
it("names the label list without a hash", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(AnnotationSetView, { output: shown })));
      await Promise.resolve();
    });
    // The line itself; the raw references stay in its closed Details, on request (AB-1's technical details).
    const line = host.querySelector("p")?.textContent ?? "";
    expect(line).toContain("with labels from the labels");
    expect(line).not.toContain("@a1b2c3");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});
