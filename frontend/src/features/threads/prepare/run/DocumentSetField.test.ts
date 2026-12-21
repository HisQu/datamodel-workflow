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
 * researcher does who searches a register for one person: the sections that name them, in several letters, ticked
 * from one search that stays as typed and filtered (PRV-176), each read with its letter's head (#104). Fictional data
 * only.
 */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en", resolvedLanguage: "en" } }),
}));
const COMMIT = "c".repeat(40);
/** A register whose letters hold sections, each led by its letter's head: its units. */
const LETTERS = {
  corpusId: "letters",
  name: "Fictional letters",
  latestVersion: { collectionId: "letters", commit: COMMIT },
  segmentation: {},
  segmentTypes: [],
  unitTypes: ["section"],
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

const letter = (documentId: string) => ({ documentId, version: "d".repeat(40) });
/** One section of a letter that names the fictional Ortwin Fabelmann, found as a unit hit with its head. */
const sectionHit = (documentId: string, ordinal: number): CorpusSearchHit => ({
  corpusVersion: LETTERS.latestVersion,
  document: letter(documentId),
  segmentPath: `section.${ordinal}`,
  documentKey: `Letter ${documentId}`,
  shortKey: null,
  snippet: { text: `Ortwin Fabelmann, section ${ordinal}`, matches: [[0, 6]] },
  unitPath: `section.${ordinal}`,
  context: { text: "Ortwin Fabelmann cler.", matches: [[0, 6]] },
  contextPath: "head",
  attached: [],
  byKey: false,
});
const HITS = [sectionHit("a", 1), sectionHit("a", 2), sectionHit("b", 1)];
const at = (documentId: string, path: string) => `${documentId}@${"d".repeat(40)}#${path}`;
// Letter a as the session reads it, for the Part chooser: its head and two sections.
const node = (
  path: string,
  segmentType: string,
  start: number,
  end: number,
  children: readonly SegmentNode[] = [],
): SegmentNode => ({ path, segmentType, start, end, context: null, children });
const LETTER_A = {
  ref: letter("a"),
  corpusId: "letters",
  key: "Letter a",
  metadata: {},
  fullText: "Fictional head. First. Second.",
  segments: [],
  unitContexts: new Map([
    ["section.1", "head"],
    ["section.2", "head"],
  ]),
  tree: node("", "entry", 0, 30, [
    node("head", "head", 0, 15),
    node("section.1", "section", 16, 22),
    node("section.2", "section", 23, 30),
  ]),
};
const READER = {
  read: () => Promise.resolve(LETTER_A),
  name: () => Promise.resolve("Letter a"),
  watch: () => () => undefined,
};

let container: HTMLDivElement;
let root: Root;
/** Each change of the entries, as the preparation is told it. */
const changed = vi.fn<(entries: readonly ThreadSubject[]) => void>();
const held = (): readonly ThreadSubject[] => changed.mock.lastCall?.[0] ?? [];

/** The field as Run preparation holds it: the entries it is given back, searching their corpus once one is chosen. */
function Holder() {
  const [entries, setEntries] = useState<readonly ThreadSubject[]>([]);
  return createElement(DocumentSetField, {
    projectId: "fictional-project",
    entries,
    searchIn: entries.length === 0 ? null : LETTERS.latestVersion,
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
    corpusVersions: [LETTERS.latestVersion],
    engine: { engine: "mongodb_search", features: [] },
    cleared: false,
    total: 3,
    nextOffset: null,
    index: "ready",
    hits: HITS,
  });
  vi.mocked(listCorpora).mockResolvedValue([LETTERS]);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => {
    const field = createElement(SourceDocumentContext.Provider, { value: READER }, createElement(Holder));
    const project = chosenProject("fictional-project", allowing(["propose_change"], "fictional-project"));
    root.render(inProjects(createElement(CorpusSelectionProvider, null, field), project));
    await vi.advanceTimersByTimeAsync(0);
  });
});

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

/** Types the name and asks for one hit per section, as the researcher does before ticking. */
async function searchSections(): Promise<void> {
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
    if (hits !== null) hits.value = "section";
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
// filter while several sections of two letters are ticked; each comes with its head, a shared head once;
// unticking drops it.
it("ticks sections of two letters from one search that stays, each read with its head, and unticks one", async () => {
  await searchSections();
  await tick(0);
  await tick(1);
  await tick(2);
  expect(field()?.value).toBe("Ortwin");
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1]).toMatchObject({ query: "Ortwin", unit: "section" });
  expect(boxes().map((box) => box.checked)).toEqual([true, true, true]);
  expect(entryBindings(held()).selection).toEqual([
    at("a", "section.1"),
    at("a", "head"),
    at("a", "section.2"),
    at("b", "section.1"),
    at("b", "head"),
  ]);
  await tick(1);
  expect(boxes().map((box) => box.checked)).toEqual([true, false, true]);
  expect(entryBindings(held()).selection).toEqual([
    at("a", "section.1"),
    at("a", "head"),
    at("b", "section.1"),
    at("b", "head"),
  ]);
});

// Spec: WA-11 ("one document can be narrowed there to one of the units its corpus declares") with #258: narrowing
// replaces the entries with one, so it is offered only while one entry is chosen; one section with its head is one.
it("offers the Part chooser for one ticked section with its head, and not once a second is ticked", async () => {
  await searchSections();
  await tick(0);
  expect(held()).toHaveLength(1);
  expect(held()[0]).toMatchObject({ segmentPath: "section.1", context: "head" });
  expect(offersPart()).toBe(true);
  await tick(1);
  expect(offersPart()).toBe(false);
  expect(held()).toHaveLength(2);
});

// Spec: review round 1, B1 and I2: a refused tick keeps every pick, the field and its reason; any change of the
// entries (here the Part chooser) drops the reason.
it("keeps the picks on a refused tick and drops its reason once the entries change", async () => {
  const choosePart = async (path: string) => {
    const part = container.querySelector('option[value="section.1"]')?.parentElement as HTMLSelectElement;
    await act(async () => {
      part.value = path;
      part.dispatchEvent(new Event("change", { bubbles: true }));
      await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
    });
  };
  const alert = () => container.querySelector('[role="alert"]')?.textContent ?? null;
  await searchSections();
  await tick(0);
  await choosePart("");
  await tick(1);
  expect([alert(), held().length, held()[0]?.segmentPath, field()?.value]).toEqual([
    "threads.prepare.documents.overlap",
    1,
    undefined,
    "Ortwin",
  ]);
  await choosePart("section.1");
  expect(alert()).toBeNull();
});
