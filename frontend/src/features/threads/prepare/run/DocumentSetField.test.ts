// @vitest-environment happy-dom
import { act, createElement, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { allowing } from "../../../../api/access/decisionFixtures";
import { listCorpora } from "../../../../api/content/corporaApi";
import type { SegmentNode } from "../../../../api/content/documentSegments";
import { searchCorpora, type CorpusSearchHit } from "../../../../api/content/searchApi";
import { TYPING_PAUSE_MILLISECONDS } from "../../../../shared/loading/afterTypingPause";
import { SourceDocumentContext } from "../../../../shared/loading/sourceDocumentReader";
import { chosenProject, inProjects } from "../../../../projects/projectContextFixture";
import { CorpusSelectionProvider } from "../../../sources";
import type { ThreadSubject } from "../threadIntent";
import DocumentSetField from "./DocumentSetField";
import { entryBindings } from "./entrySelection";

/**
 * Choosing the entries one Run reads together (WA-11, FR-MODEL-9: "Experts select 1–N entries as one subject"), as a
 * researcher does who searches a register for one person: the parts that name them, in several documents, ticked
 * from one search that stays as typed and filtered (PRV-176), each read with its document's head (#104). Fictional data
 * only.
 */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en", resolvedLanguage: "en" } }),
}));
const COMMIT = "c".repeat(40);
/** A register whose documents hold parts, each led by its document's head: its units. */
const DOCUMENTS = {
  corpusId: "documents",
  name: "Fictional documents",
  latestVersion: { collectionId: "documents", commit: COMMIT },
  segmentation: {},
  segmentTypes: [],
  unitTypes: ["part"],
  writesShortKeys: false,
  segmentLabels: {},
};
// The project's corpora, as Documents lists them.
vi.mock("../../../../api/content/corporaApi", () => ({ listCorpora: vi.fn() }));
// The filter panel's lists of attached data stay loading: they are the attached filter's own concern.
vi.mock("../../../../api/content/searchApi", async (original) => ({
  ...(await original()),
  readSearchEngine: vi.fn().mockResolvedValue({ engine: "mongodb_search", features: [] }),
  searchCorpora: vi.fn(),
  readAttachedChoices: vi.fn(() => new Promise(() => undefined)),
}));

const versionOf = (documentId: string) => ({ documentId, version: "d".repeat(40) });
/** One part of a document that names the fictional Ortwin Fabelmann, found as a unit hit with its head. */
const partHit = (documentId: string, ordinal: number): CorpusSearchHit => ({
  corpusVersion: DOCUMENTS.latestVersion,
  document: versionOf(documentId),
  segmentPath: `part.${ordinal}`,
  documentKey: `Document ${documentId}`,
  shortKey: null,
  snippet: { text: `Ortwin Fabelmann, part ${ordinal}`, matches: [[0, 6]] },
  unitPath: `part.${ordinal}`,
  context: { text: "Ortwin Fabelmann cler.", matches: [[0, 6]] },
  contextPath: "head",
  attached: [],
  byKey: false,
});
const HITS = [partHit("a", 1), partHit("a", 2), partHit("b", 1)];
const at = (documentId: string, path: string) => `${documentId}@${"d".repeat(40)}#${path}`;
// Document a as the session reads it, for the Part chooser: its head and two parts.
const node = (
  path: string,
  segmentType: string,
  start: number,
  end: number,
  children: readonly SegmentNode[] = [],
): SegmentNode => ({ path, segmentType, start, end, context: null, children });
const DOCUMENT_A = {
  ref: versionOf("a"),
  corpusId: "documents",
  key: "Document a",
  metadata: {},
  fullText: "Fictional head. First. Second.",
  segments: [],
  unitContexts: new Map([
    ["part.1", "head"],
    ["part.2", "head"],
  ]),
  tree: node("", "entry", 0, 30, [
    node("head", "head", 0, 15),
    node("part.1", "part", 16, 22),
    node("part.2", "part", 23, 30),
  ]),
};
const READER = {
  read: () => Promise.resolve(DOCUMENT_A),
  name: () => Promise.resolve("Document a"),
  watch: () => () => undefined,
};

let container: HTMLDivElement;
let root: Root;
/** Each change of the entries, as the preparation is told it. */
const changed = vi.fn<(entries: readonly ThreadSubject[]) => void>();
const held = (): readonly ThreadSubject[] => changed.mock.lastCall?.[0] ?? [];

/** The field as Run preparation holds it: the entries it is given back, searching their corpus once one is chosen. */
function Holder({ initial }: { readonly initial: readonly ThreadSubject[] }) {
  const [entries, setEntries] = useState(initial);
  return createElement(DocumentSetField, {
    projectId: "fictional-project",
    entries,
    searchIn: entries.length === 0 ? null : DOCUMENTS.latestVersion,
    onChange: (next) => {
      setEntries(next);
      changed(next);
    },
    disabled: false,
    needed: null,
    oneRun: true,
  });
}

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  vi.mocked(searchCorpora).mockResolvedValue({
    corpusVersions: [DOCUMENTS.latestVersion],
    engine: { engine: "mongodb_search", features: [] },
    cleared: false,
    total: 3,
    nextOffset: null,
    index: "ready",
    hits: HITS,
  });
  vi.mocked(listCorpora).mockResolvedValue([DOCUMENTS]);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await mount([]);
});

/** The field in its providers, holding `initial` (a new holder each time). */
async function mount(initial: readonly ThreadSubject[]): Promise<void> {
  await act(async () => {
    const holder = createElement(Holder, { key: initial.length, initial });
    const field = createElement(SourceDocumentContext.Provider, { value: READER }, holder);
    const project = chosenProject("fictional-project", allowing(["propose_change"], "fictional-project"));
    root.render(inProjects(createElement(CorpusSelectionProvider, null, field), project));
    await vi.advanceTimersByTimeAsync(0);
  });
}

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const field = () => container.querySelector<HTMLInputElement>('input[type="search"]');
const boxes = () => [...container.querySelectorAll<HTMLInputElement>('li input[type="checkbox"]')];
const offersPart = () => container.textContent.includes("threads.prepare.documents.wholeDocument");

/** Types the name and asks for one hit per part, as the researcher does before ticking. */
async function searchParts(): Promise<void> {
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field(), "Ortwin");
    field()?.dispatchEvent(new Event("input", { bubbles: true }));
    [...container.querySelectorAll("button")]
      .find((button) => button.textContent.includes("search.attached.filters"))
      ?.click();
    await Promise.resolve();
  });
  const hits = container.querySelector<HTMLSelectElement>('select[data-filter="unit"]');
  await act(async () => {
    if (hits !== null) hits.value = "part";
    hits?.dispatchEvent(new Event("change", { bubbles: true }));
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
}

async function tick(index: number): Promise<void> {
  await act(async () => {
    boxes()[index]?.click();
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
}

// Spec: WA-11 and FR-MODEL-9 with PRV-176 and #104 (T-17: "I search, tick the passages and documents I mean, and start
// one Run that reads them together, each passage with its document's head"): the search keeps its query and its "Hits"
// filter while several parts of two documents are ticked; each comes with its head, a shared head once;
// unticking drops it.
it("ticks parts of two documents from one search that stays, each read with its head, and unticks one", async () => {
  await searchParts();
  await tick(0);
  await tick(1);
  await tick(2);
  expect(field()?.value).toBe("Ortwin");
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1]).toMatchObject({ query: "Ortwin", unit: "part" });
  expect(boxes().map((box) => box.checked)).toEqual([true, true, true]);
  expect(entryBindings(held()).selection).toEqual([
    at("a", "part.1"),
    at("a", "head"),
    at("a", "part.2"),
    at("b", "part.1"),
    at("b", "head"),
  ]);
  await tick(1);
  expect(boxes().map((box) => box.checked)).toEqual([true, false, true]);
  expect(entryBindings(held()).selection).toEqual([
    at("a", "part.1"),
    at("a", "head"),
    at("b", "part.1"),
    at("b", "head"),
  ]);
});

// Spec: WA-11 ("one document can be narrowed there to one of the units its corpus declares") with #258: narrowing
// replaces the entries with one, so it is offered only while one entry is chosen; one part with its head is one.
it("offers the Part chooser for one ticked part with its head, and not once a second is ticked", async () => {
  await searchParts();
  await tick(0);
  expect(held()).toHaveLength(1);
  expect(held()[0]).toMatchObject({ segmentPath: "part.1", context: "head" });
  expect(offersPart()).toBe(true);
  await tick(1);
  expect(offersPart()).toBe(false);
  expect(held()).toHaveLength(2);
});

// Spec: WA-11 ("one document can be narrowed there to one of the units its corpus declares"), the start from a
// document page: the whole document narrows to the ticked part with its head, and untick of the last part removes it.
it("narrows a whole document to a ticked part, and an untick of its last part removes the document", async () => {
  await searchParts();
  await tick(0);
  const part = container.querySelector('option[value="part.1"]')?.parentElement as HTMLSelectElement;
  await act(async () => {
    part.value = "";
    part.dispatchEvent(new Event("change", { bubbles: true }));
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
  expect(held()).toEqual([expect.objectContaining({ label: "Document a" })]);
  await tick(1);
  expect(held()).toEqual([expect.objectContaining({ segmentPath: "part.2", context: "head" })]);
  expect(container.querySelector('[role="alert"]')).toBeNull();
  await tick(1);
  expect(held()).toEqual([]);
});

// Spec: W-15 S-1 with review round 1's B1 and I2: a tick past 200 references is refused, every pick, the field and its
// query stay, and the reason goes once the entries change (here a card's remove button).
it("refuses a tick past 200 references, keeps the picks and drops the reason once the entries change", async () => {
  const part = (ordinal: number) => ({ document: versionOf("c"), label: "Document c", segmentPath: `part.${ordinal}` });
  await mount(Array.from({ length: 199 }, (_, index) => ({ ...part(index + 1), context: "head" })));
  await searchParts();
  await tick(0);
  const alert = () => container.querySelector('[role="alert"]')?.textContent ?? null;
  expect([alert(), changed.mock.calls.length, field()?.value]).toEqual([
    "threads.prepare.documents.limit",
    0,
    "Ortwin",
  ]);
  await act(async () => {
    container.querySelector<HTMLButtonElement>('button[aria-label="threads.prepare.documents.remove"]')?.click();
    await vi.advanceTimersByTimeAsync(0);
  });
  expect([alert(), held().length]).toEqual([null, 198]);
});

// Spec: IM-DOCUMENTS, 16 Nov ("the navigation keeps its proportions while a search runs"), with W-15 S-1 (one corpus
// version) and the review of 21 Dec, finding 1: the first tick narrows the search to its corpus version; while that
// search loads, the other corpus's rows keep their place and their corpus name, and can't be ticked.
it("keeps the rows of the wider search in place but out of reach while the first tick narrows it", async () => {
  const OTHERS = { ...DOCUMENTS, corpusId: "others", name: "Fictional others" };
  const other = { ...partHit("x", 1), corpusVersion: { collectionId: "others", commit: COMMIT } };
  vi.mocked(listCorpora).mockResolvedValue([DOCUMENTS, { ...OTHERS, latestVersion: other.corpusVersion }]);
  const answer = { corpusVersions: [], engine: { engine: "mongodb_search", features: [] }, cleared: false };
  const page = { ...answer, total: 2, nextOffset: null, index: "ready" as const, hits: [partHit("a", 1), other] };
  let narrowed: (found: typeof page) => void = () => undefined;
  vi.mocked(searchCorpora)
    .mockResolvedValueOnce(page)
    .mockReturnValueOnce(new Promise((resolve) => (narrowed = resolve)));
  // Mounted anew, so Documents reads both corpora.
  await act(async () => {
    root.render(createElement("div"));
    await Promise.resolve();
  });
  await mount([]);
  await searchParts();
  await tick(0);
  const otherRow = () => boxes()[1]?.closest("li");
  expect([boxes().length, otherRow()?.closest("[inert]") != null]).toEqual([2, true]);
  expect(otherRow()?.textContent).toContain("Fictional others");
  expect(held().map((entry) => entry.document.documentId)).toEqual(["a"]);
  await act(async () => {
    narrowed({ ...page, total: 1, hits: [partHit("a", 1)] });
    await vi.advanceTimersByTimeAsync(0);
  });
  expect([boxes().length, boxes()[0]?.closest("[inert]") != null, boxes()[0]?.checked]).toEqual([1, false, true]);
});
