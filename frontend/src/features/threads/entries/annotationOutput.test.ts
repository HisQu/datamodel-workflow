import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import type { AnnotationSet, HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import type { LoadState } from "../../../shared/loading/useLoad";
import AnnotationOutput from "./AnnotationOutput";
import { HumanStepRequestedBody } from "./HumanStepEntries";
import { StepOutputBody } from "./TurnEntries";

const loading = vi.hoisted<{
  state: LoadState<string | null>;
  load: ((signal: AbortSignal) => Promise<string | null>) | null;
}>(() => ({
  state: { status: "loaded", value: "Fictional chapter" },
  load: null,
}));
vi.mock("../../../shared/loading/useLoad", () => ({
  useLoad: (load: (signal: AbortSignal) => Promise<string | null>) => {
    loading.load = load;
    return { state: loading.state };
  },
}));
vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../page/threadPageContext", () => ({ useThreadContext: () => ({ openHumanStepEntry: null, supersededRequests: new Set<number>(), mayWrite: false }) }));

const output: AnnotationSet = {
  output_kind: "annotations",
  document: "doc-1@original-blob",
  label_list: "labels-1@labels-blob",
  annotations: [{ segment: "doc-1@original-blob#paragraph.1", start: 0, end: 8, quote: "goodwill", label: "asset", note: "Check the figure" }],
};
const render = (element: ReturnType<typeof createElement>) => renderToStaticMarkup(createElement(MemoryRouter, null, element));

beforeEach(async () => {
  await i18n.changeLanguage("en");
  loading.state = { status: "loaded", value: "Fictional chapter" };
  vi.clearAllMocks();
});

describe("Thread annotation entries", () => {
  it("shows the document name and anchors in step outputs and review inputs", () => {
    const payload: HumanStepRequestedPayload = {
      kind: "human_step_requested", step_key: "review", step: "step@blob", instructions: "Review the annotations",
      inputs: [{ slot: "annotations", part: "result", from_entry: 4, text: "Annotations of document doc-1@original-blob", value: output }],
      response: { kind: "review_output", input: "annotations", comment: "optional" },
    };
    const entries = [
      createElement(StepOutputBody, { payload: { kind: "step_output", turn_id: "turn-1", part: "result", output } }),
      createElement(HumanStepRequestedBody, { entry: { number: 5 } as ThreadEntry, payload }),
    ];
    for (const entry of entries) {
      const html = render(entry);
      expect(html).toContain("1 annotation of Fictional chapter");
      expect(html).toContain("goodwill");
      expect(html).toContain("Check the figure");
      expect(html).toContain("/sources/doc-1@original-blob");
      expect(html).not.toContain("Annotations of document doc-1");
    }
  });

  it.each<Readonly<Record<string, string>>>([{ title: "Original title" }, { title: "  " }, {}])("reads the exact version and falls back from title to key: %j", async (metadata) => {
    vi.mocked(readSourceDocument).mockResolvedValue({ ref: { documentId: "doc-1", version: "original-blob" }, key: "fictional/chapter", metadata, fullText: "", segments: [] });
    render(createElement(AnnotationOutput, { output }));
    const signal = new AbortController().signal;
    expect(await loading.load?.(signal)).toBe(metadata["title"]?.trim() || "fictional/chapter");
    expect(readSourceDocument).toHaveBeenCalledWith({ documentId: "doc-1", version: "original-blob" }, signal);
  });

  it.each(["loading", "failed"])("keeps the reference readable when %s", (status) => {
    loading.state = status === "loading" ? { status: "loading" } : { status: "failed", error: { kind: "unexpected", cause: "fictional failure" } };
    expect(render(createElement(AnnotationOutput, { output }))).toContain("1 annotation of doc-1@original-blob");
  });
});
