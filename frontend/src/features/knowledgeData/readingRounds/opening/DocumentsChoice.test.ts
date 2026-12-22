// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { searchCorpora, type CorpusSearchHit } from "../../../../api/content/searchApi";
import { TYPING_PAUSE_MILLISECONDS } from "../../../../shared/loading/afterTypingPause";
import "../../../../i18n";
import DocumentsChoice from "./DocumentsChoice";

const { listed } = vi.hoisted(() => ({ listed: vi.fn(() => [] as readonly object[]) }));
/** A round's documents found by the one search over a fictional register; its own document lists stay empty but once. */
const COMMIT = "c".repeat(40);
const REGISTER = {
  corpusId: "register",
  name: "Fictional register",
  latestVersion: { collectionId: "register", commit: COMMIT },
  segmentation: {},
  segmentTypes: [],
  unitTypes: [],
  writesShortKeys: false,
  segmentLabels: {},
};
vi.mock("../../../sources", async (original) => ({
  ...(await original()),
  useCorpusSelection: () => ({ corpora: { status: "loaded", value: [REGISTER] } }),
  useDocumentList: () => ({ documents: listed(), hasMore: false, loadingMore: false, loadMore: () => undefined }),
  DocumentList: () => null,
}));
vi.mock("../../../../api/content/searchApi", async (original) => ({
  ...(await original()),
  readSearchEngine: vi.fn().mockResolvedValue({ engine: "mongodb_search", features: [] }),
  searchCorpora: vi.fn(),
  readAttachedChoices: vi.fn(() => new Promise(() => undefined)),
}));
vi.mock("../../../../shell/workspace/useWorkspace", () => ({
  useWorkspace: () => ({ open: vi.fn(), addressOf: (route: string) => route }),
}));

const hitOf = (documentId: string): CorpusSearchHit => ({
  corpusVersion: REGISTER.latestVersion,
  document: { documentId, version: "d".repeat(40) },
  segmentPath: null,
  documentKey: `Entry ${documentId}`,
  shortKey: null,
  snippet: { text: "Ortwin Fabelmann", matches: [[0, 6]] },
  unitPath: null,
  context: null,
  contextPath: null,
  attached: [],
  byKey: false,
});
type Answer = Awaited<ReturnType<typeof searchCorpora>>;
const answerOf = (hit: CorpusSearchHit): Answer => ({
  corpusVersions: [REGISTER.latestVersion],
  engine: { engine: "mongodb_search", features: [] },
  cleared: false,
  total: 1,
  nextOffset: null,
  index: "ready",
  hits: [hit],
});

let host: HTMLDivElement;
let root: Root;
const onChange = vi.fn();

beforeEach(() => {
  vi.useFakeTimers();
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
  vi.clearAllMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function chosen(): Promise<void> {
  const choice = createElement(DocumentsChoice, { projectId: "fictional-project", ticked: new Map(), onChange });
  await act(async () => {
    root.render(createElement(MemoryRouter, null, choice));
    await Promise.resolve();
  });
}

async function type(text: string): Promise<void> {
  const field = host.querySelector<HTMLInputElement>("input[type=search]");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, text);
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
}

// Spec: IM-DOCUMENTS, 16 Nov ("the navigation keeps its proportions while a search runs"), with the contract of
// 21 Dec ("nothing stale can be acted on") and the review's finding 5: while a second query loads, the round's
// search keeps the first answer's rows in place and out of reach; the new answer's rows tick their document.
it("keeps the rows of the last answer out of reach while the round's next search loads", async () => {
  let second: (found: Answer) => void = () => undefined;
  vi.mocked(searchCorpora)
    .mockResolvedValueOnce(answerOf(hitOf("doc-1")))
    .mockReturnValueOnce(new Promise((resolve) => (second = resolve)));
  await chosen();
  await type("Ortwin");
  await type("Ortwin Fabelmann");
  const pick = () => host.querySelector<HTMLButtonElement>("li button");
  expect([pick()?.textContent.includes("Entry doc-1"), pick()?.closest("[inert]") != null]).toEqual([true, true]);
  await act(async () => {
    second(answerOf(hitOf("doc-2")));
    await Promise.resolve();
  });
  expect(pick()?.closest("[inert]")).toBeNull();
  await act(async () => {
    pick()?.click();
    await Promise.resolve();
  });
  expect(onChange).toHaveBeenCalledTimes(1);
  expect([...(onChange.mock.lastCall?.[0] as ReadonlyMap<string, unknown>).keys()]).toEqual(["doc-2"]);
});

// Spec: the button's own words, "Tick all 2 shown".
it("ticks every document shown at once", async () => {
  listed.mockReturnValue(["doc-1", "doc-2"].map((documentId) => ({ ref: { documentId }, key: documentId })));
  await chosen();
  await act(async () => {
    [...host.querySelectorAll("button")].find((button) => button.textContent === "Tick all 2 shown")?.click();
    await Promise.resolve();
  });
  expect([...(onChange.mock.lastCall?.[0] as ReadonlyMap<string, unknown>).keys()]).toEqual(["doc-1", "doc-2"]);
});
