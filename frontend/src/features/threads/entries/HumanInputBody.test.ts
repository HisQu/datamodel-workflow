// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type {
  AnnotationSet,
  HumanInputPayload,
  HumanStepRequestedPayload,
  StructuredOutput,
} from "../../../api/threads/liveMessages";
import { HumanInputBody } from "./HumanStepEntries";

// Fictional text and annotations.
const head = "Ada Curator of Quellmar";
const sourceDocument = {
  fullText: head,
  segments: [{ segmentPath: "head", segmentType: "head", text: head, start: 0, end: head.length }],
};

vi.mock("../../sources/document/useSourceDocument", () => ({
  useSourceDocument: () => ({
    state: { status: "loaded", value: sourceDocument },
    reload: () => undefined,
    refresh: () => undefined,
  }),
}));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: () =>
    Promise.resolve({
      name: "Labels",
      content: {
        kind: "label_list",
        definition: {
          labels: [
            { key: "person", name: "Person" },
            { key: "place", name: "Ort" },
          ],
        },
      },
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

const answer = (result: AnnotationSet): HumanInputPayload => ({
  kind: "human_input",
  answers_entry: 13,
  comment: null,
  choice: null,
  result,
});

let host: HTMLDivElement;
let root: Root;

async function render(payload: HumanInputPayload, withReviewed = true) {
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(HumanInputBody, { payload, reviewed: withReviewed ? reviewed : undefined }),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  }); // the label list loads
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
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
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

  // Sol r1 finding 4: the request may be a page further back, so nothing says the result was reviewed.
  it("still shows the sent set when the request is not loaded, without judging it", async () => {
    await render(answer({ ...reviewed, annotations: reviewed.annotations.slice(0, 1) }), false);
    const { note, open, spans } = shown();
    expect(note).toContain("threads.humanStep.sentAResult");
    expect(note).not.toContain("threads.humanStep.sentResult");
    expect({ open, spans }).toEqual({ open: true, spans: ["Ada Curator"] });
  });
});

// Spec: the DMW orchestrator, 16 Nov (walk of "Release the knowledge data"): an answer says what kind of answer it
// was; "the reviewed result" only where a result was reviewed. A release step's answer is its part of the release.
it("names a release step's answer by its part, not as a reviewed result", async () => {
  const release = { output_kind: "value", value_kind: "release_request", value: {} } as unknown as StructuredOutput;
  const request = {
    kind: "human_step_requested",
    step: "describe@1",
    instructions: "",
    inputs: [],
    response: { kind: "release_part", part: "metadata", input: "release" },
  } as unknown as HumanStepRequestedPayload;
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(HumanInputBody, {
            payload: { kind: "human_input", answers_entry: 3, comment: null, choice: null, result: release },
            reviewed: release,
            request,
          }),
        ),
      ),
    );
    await Promise.resolve();
  });
  expect(shown().note).toContain("threads.humanStep.sentReleasePart");
  expect(shown().note).not.toContain("threads.humanStep.sentResult");
});

// Spec: the owner, 14 Dec ("why is nothign being done after i did the send back?"): a curator's answer in a review
// step says what they decided, a send-back as sent back to be revised, never as a sent result.
it("names a review answer by its decision", async () => {
  const changeSet = { output_kind: "value", value_kind: "change_set", value: {} } as unknown as StructuredOutput;
  const payload: HumanInputPayload = {
    kind: "human_input",
    answers_entry: 12,
    comment: "Fictional: say which term it is not.",
    choice: null,
    result: changeSet,
    review: { decision: "request_changes" },
  };
  await act(async () => {
    root.render(withWorkspace(createElement(MemoryRouter, null, createElement(HumanInputBody, { payload }))));
    await Promise.resolve();
  });
  expect(shown().note).toContain("threads.humanStep.decided.request_changes");
  expect(shown().note).not.toContain("threads.humanStep.sentResult");
});
