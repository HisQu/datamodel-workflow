// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type * as Entries from "../../threads/prepare/run/entrySelection";
import DocumentAtVersion from "./DocumentAtVersion";

/**
 * Work started on a document binds the corpus that holds it, as the server reads it, not the
 * corpus worked in elsewhere (BA16-07, Sol S1). Fictional data only.
 */

const prepare = vi.hoisted(() => vi.fn());
const corpus = (corpusId: string) => ({
  corpusId,
  name: corpusId,
  latestVersion: { collectionId: corpusId, commit: "c1" },
  segmentation: {},
});
const PLAY = { documentId: "plays-1", version: "d1" };
const SEGMENTS = ["head", "subentry.1", "subentry.2"].map((segmentPath) => ({
  segmentPath,
  segmentType: segmentPath.split(".")[0] ?? "",
  text: "",
  start: 0,
  end: 0,
}));
// As the server serves them: each regest is led by the head (#104).
const UNIT_CONTEXTS = new Map([
  ["subentry.1", "head"],
  ["subentry.2", "head"],
]);
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "project" }),
  chosenProjectDecision: () => ({ refusal: null, concern: null, remedy: null, projectId: "project" }),
}));
vi.mock("../../threads/prepare", async () => ({
  useThreadPreparation: () => ({ prepare }),
  withContext: (await vi.importActual<typeof Entries>("../../threads/prepare/run/entrySelection")).withContext,
}));
vi.mock("../corpus/corpusSelectionContext", () => ({
  // The corpus worked in is "letters"; the open document is held by "plays".
  useCorpusSelection: () => ({
    corpora: { status: "loaded", value: [corpus("letters"), corpus("plays")] },
    selectedCorpus: corpus("letters"),
  }),
}));
vi.mock("./useSourceDocument", () => ({
  useSourceDocument: () => ({
    state: {
      status: "loaded",
      value: {
        ref: PLAY,
        corpusId: "plays",
        key: "Play 1",
        metadata: {},
        fullText: "",
        segments: SEGMENTS,
        unitContexts: UNIT_CONTEXTS,
      },
    },
    reload: vi.fn(),
  }),
}));
vi.mock("./DocumentHeader", () => ({
  default: ({ onStartThread }: { onStartThread: (() => void) | null }) =>
    createElement(
      "button",
      { type: "button", disabled: onStartThread === null, onClick: onStartThread ?? undefined },
      "start",
    ),
}));
vi.mock("./DocumentView", () => ({ default: () => createElement("p", null, "whole document") }));
vi.mock("./SegmentFocus", () => ({ default: () => createElement("p", null, "focused segment") }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
});

it("starts work on a document with the corpus that holds it, not the corpus worked in", async () => {
  await act(async () => {
    root.render(createElement(DocumentAtVersion, { reference: PLAY, segmentPath: null }));
    await Promise.resolve();
  });
  await act(async () => {
    host.querySelector("button")?.click();
    await Promise.resolve();
  });
  expect(prepare).toHaveBeenCalledExactlyOnceWith(
    expect.objectContaining({ entries: [expect.objectContaining({ document: PLAY })], corpusVersion: "plays@c1" }),
  );
});

it("shows a focused segment alone, not the whole document under it (F27, W-09)", async () => {
  await act(async () => {
    root.render(createElement(DocumentAtVersion, { reference: PLAY, segmentPath: "act.1" }));
    await Promise.resolve();
  });
  expect(host.textContent).toContain("focused segment");
  expect(host.textContent).not.toContain("whole document");
  await act(async () => {
    root.render(createElement(DocumentAtVersion, { reference: PLAY, segmentPath: null }));
    await Promise.resolve();
  });
  expect(host.textContent).toContain("whole document");
});

it("starts work on a focused regest with its head and without the other regest (#104)", async () => {
  await act(async () => {
    root.render(createElement(DocumentAtVersion, { reference: PLAY, segmentPath: "subentry.2" }));
    await Promise.resolve();
  });
  await act(async () => {
    host.querySelector("button")?.click();
    await Promise.resolve();
  });
  expect(prepare).toHaveBeenCalledExactlyOnceWith(
    expect.objectContaining({
      entries: [expect.objectContaining({ document: PLAY, segmentPath: "subentry.2", context: "head" })],
    }),
  );
});
