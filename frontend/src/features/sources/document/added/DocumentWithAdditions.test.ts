// @vitest-environment happy-dom
import { act, createElement, StrictMode, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../../../i18n";
import { listDocumentAnnotationSets } from "../../../../api/content/documentAnnotationsApi";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import { listDocumentResults } from "../../../../api/knowledgeData/knowledgeDataApi";
import { getRegest } from "../../../../api/knowledgeData/regestApi";
import type { ServedRegestView } from "../../../../vendor/regest-view";
import { servedRegest, type FixtureStatement } from "../../../../vendor/regest-view/testing/servedRegest";

type RegestSource = ServedRegestView["parts"][number];
import { ALLOWED } from "../../../../api/access/decisionFixtures";
import { chosenProjectDecision } from "../../../../projects/projectContext";
import { setStoredString } from "../../../../shared/storage/storedString";
import DocumentWithAdditions from "./DocumentWithAdditions";

vi.mock("../../../../api/content/documentAnnotationsApi", async (original) => ({
  ...(await original()),
  listDocumentAnnotationSets: vi.fn(),
}));
vi.mock("../../../../api/content/documentQuestionsApi", () => ({
  listDocumentQuestions: vi.fn().mockResolvedValue([]),
}));
vi.mock("../../../../api/knowledgeData/knowledgeDataApi", async (original) => ({
  ...(await original()),
  listDocumentResults: vi.fn(),
}));
vi.mock("../../../../api/knowledgeData/regestApi", () => ({ getRegest: vi.fn() }));
vi.mock("../../../threads/data/useProjectThreads", () => ({
  useProjectThreads: () => ({ state: { status: "loaded", value: [] } }),
}));
vi.mock("../../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "project" }),
  chosenProjectDecision: vi.fn(),
}));
// Labels and terms are named by their owners; here by their keys and local names.
vi.mock("../../../annotation/useLabelListNames", () => ({ useLabelListNames: () => null }));
vi.mock("../../../ontology/terms/termNames", () => ({
  useTermCards: () => null,
  useTermCardsByCommit: (_project: string | null, commits: readonly string[]) =>
    new Map(commits.map((commit) => [commit, null])),
  termName: (iri: string) => iri.split("#").at(-1),
}));
// The project binds no view profile (AB-5): every row shows.
vi.mock("../../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  getRoleItem: vi.fn().mockRejectedValue(new Error("no role bound")),
}));
vi.mock("../../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
  useWorkspace: () => workspace,
}));
const workspace = { open: vi.fn() };
vi.mock("./AnnotationSetEdit", () => ({
  default: ({ reference, onClose }: { reference: string; onClose: () => void }) =>
    createElement("button", { type: "button", onClick: onClose }, `span editor on ${reference}`),
}));
// What the project's live Threads say about the document: a change makes the page read again.
let activity = "first";
vi.mock("./documentActivity", () => ({ documentActivity: () => activity }));
vi.mock("../../../chatReferences", async (original) => ({
  ...(await original()),
  SelectionToChat: ({ children }: { children: unknown }) => children,
  AskInChatButton: ({ subject }: { subject: { reference: string } }) =>
    createElement("span", null, `asks about ${subject.reference}`),
}));

// A fictional register entry; no real person or source.
const HEAD = "Ortwin Fabelmann, cleric.";
const SUBENTRY = "1. Asks for a benefice in Sonstwo; granted.";
const DOCUMENT: SourceDocument = {
  ref: { documentId: "01a18493-0000-7000-8000-000000000002", version: "d".repeat(40) },
  corpusId: "fictional-corpus",
  key: "1/1",
  metadata: {},
  fullText: `${HEAD}\n${SUBENTRY}`,
  unitContexts: new Map(),
  tree: { segmentType: "entry", path: "", start: 0, end: 0, context: null, children: [] },
  segments: [
    { segmentPath: "head", segmentType: "head", text: HEAD, start: 0, end: HEAD.length },
    {
      segmentPath: "subentry.1",
      segmentType: "subentry",
      text: SUBENTRY,
      start: HEAD.length + 1,
      end: HEAD.length + 1 + SUBENTRY.length,
    },
  ],
};
const SHOWN = `${DOCUMENT.ref.documentId}@${DOCUMENT.ref.version}`;
const SET_ITEM = "01a18493-0000-7000-8000-000000000001";
/** A merged content set at the blob `blob` repeated. */
const merged = (blob: string) => ({
  reference: `${SET_ITEM}@${blob.repeat(40)}`,
  name: "Annotations of a fictional entry",
  state: "merged" as const,
  changeSetId: null,
  origin: [],
  annotationSet: {
    output_kind: "annotations" as const,
    document: SHOWN,
    label_list: `labels@${"b".repeat(40)}`,
    annotations: [],
  },
});
// The graph's sources: the text once, with opaque keys; the regest reads them, never shows them.
const SOURCES: RegestSource[] = DOCUMENT.segments.map((segment) => ({
  key: `urn:source:${segment.segmentPath}`,
  text: segment.text,
  start: segment.start,
  end: segment.end,
  parents: [],
  kind: null,
  ordinal: null,
}));
const EMPTY = servedRegest([], { parts: SOURCES });
const TERMS = "https://example.invalid/fictional#";
const START = HEAD.length + 4,
  END = HEAD.length + 34;
const claim = (property: string, number = 1): FixtureStatement => ({
  number,
  says: [[`${TERMS}petition`, `${TERMS}${property}`, `${TERMS}Sonstwo`]],
  words: [{ start: START, end: END, quote: SUBENTRY.slice(3, 33), source: "urn:source:subentry.1" }],
});
const MODEL = `fictional-model@${"c".repeat(40)}`;
const recorded = (results: { source: string; statements: FixtureStatement[] }[], sources = SOURCES): ServedRegestView =>
  servedRegest(
    results.map((result) => ({ ...result, model: MODEL })),
    { parts: sources },
  );
const ACCEPTED = recorded([{ source: "thread#4", statements: [claim("in")] }]);
function withClaim() {
  vi.mocked(getRegest).mockResolvedValue(ACCEPTED);
  vi.mocked(listDocumentResults).mockResolvedValue([
    {
      source: "thread#4",
      iri: "",
      state: "accepted",
      kind: "instance_data",
      document: "another@version",
      labelList: null,
      statements: 1,
      generation: "human_review",
      recordedAt: "2026-11-05T12:00:00Z",
      review: null,
      subject: null,
      processSchema: null,
      madeBy: "fictional-person",
      documents: [],
      runTitle: null,
      annotationSet: null,
    },
  ]);
}
let host: HTMLDivElement;
let root: Root;

/** `strict`: under StrictMode, whose replayed effects a start by itself must survive. */
async function render(strict = false) {
  const view = createElement(
    MemoryRouter,
    null,
    createElement(DocumentWithAdditions, { projectId: "project", document: DOCUMENT }),
  );
  await act(async () => {
    root.render(strict ? createElement(StrictMode, null, view) : view);
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}
const button = (text: string) => [...host.querySelectorAll("button")].find((each) => each.textContent === text);
// Counted without the label tags of the bars drawn under the text (Johannes, 4 Nov 10:46: statements' spans as bars).
const occurrences = (text: string) => {
  const copy = host.cloneNode(true) as HTMLElement;
  copy.querySelectorAll("[data-annotation-source] ~ span.select-none").forEach((tag) => {
    tag.remove();
  });
  return copy.textContent.split(text).length - 1;
};

beforeEach(() => {
  setStoredString("dmw.regest.detailLevel", null);
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Element.prototype.scrollIntoView = vi.fn();
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([]);
  vi.mocked(listDocumentResults).mockResolvedValue([]);
  vi.mocked(getRegest).mockResolvedValue(EMPTY);
  vi.mocked(chosenProjectDecision).mockReturnValue(ALLOWED);
  window.localStorage.clear();
  workspace.open.mockClear();
  activity = "first";
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
});

// Spec: R5/Johannes, 6 Nov: Daniel's entity layer starts off; factoid bars always remain.
it("hides only entity annotations until their readability checkbox is switched on", async () => {
  withClaim();
  const set = merged("a");
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([
    {
      ...set,
      annotationSet: {
        ...set.annotationSet,
        annotations: [
          {
            segment: `${SHOWN}#head`,
            start: 0,
            end: 6,
            quote: "Ortwin",
            label: "person",
            note: "Fictional entity note",
          },
        ],
      },
    },
  ]);
  await render();
  expect(host.textContent).not.toContain("Fictional entity note");
  const toggle = host.querySelector<HTMLInputElement>('input[type="checkbox"]');
  expect(toggle?.closest("label")?.textContent).toBe("Entities");
  expect(host.querySelector("[data-evidence-at]")).not.toBeNull();
  act(() => {
    toggle?.click();
  });
  expect(host.textContent).toContain("Fictional entity note");
  expect(host.querySelector("[data-evidence-at]")).not.toBeNull();
  act(() => {
    toggle?.click();
  });
  expect(host.textContent).not.toContain("Fictional entity note");
  expect(host.querySelector("[data-evidence-at]")).not.toBeNull();
});

// Spec: #202 step 8, Daniel levels 19–27: names, not addresses; only Technical adds graph identities and
// where each anchor landed, and choosing it never changes the saved level of the other pages.
it("exposes the graph's anchor outcomes and addresses only at the technical level", async () => {
  setStoredString("dmw.regest.detailLevel", "essentials");
  withClaim();
  await render();
  const anchor = `placed urn:source:subentry.1 ${String(START)}–${String(END)}`;
  expect(host.querySelector("[data-statements]")?.textContent).toContain("in");
  expect(host.textContent).not.toContain(anchor);
  expect(host.textContent).not.toContain("urn:source");
  act(() => {
    button("Details")?.click();
  });
  expect(host.textContent).not.toContain(anchor);
  act(() => {
    button("Technical")?.click();
  });
  expect(host.textContent).toContain(anchor);
  act(() => {
    button("Essentials")?.click();
  });
  expect(host.textContent).not.toContain(anchor);
});

// Spec: O-1, his words: "condense and nonredundant". The text shows once; a statement shows beside its
// part without quoting it, and a place it names as a value is not repeated on a line of its own.
it("shows the text once, and each statement once, beside its part, without its quote", async () => {
  withClaim();
  await render();
  expect(occurrences("cleric.")).toBe(1);
  expect(occurrences("Asks for a benefice")).toBe(1);
  const lines = [...host.querySelectorAll("[data-statements]")];
  expect(lines.map((line) => line.getAttribute("data-statements"))).toEqual(["thread#4#1"]);
  expect(lines[0]?.textContent).toContain("#1");
  expect(lines[0]?.textContent).toContain("in");
  expect(host.querySelector("q, blockquote")).toBeNull();
  // Usability round 5 (4 Nov), P3: "'Statements · Open' doesn't say where it leads"; a link says where it leads (IM-THREAD).
  expect([...host.querySelectorAll("a")].map((link) => link.textContent)).toContain("Open their result");
});

it("keeps each result's pinned wording while showing their shared source text once", async () => {
  // Spec: R4-R1-02/04: exact selected result keys and vocabulary contexts come from D.
  vi.mocked(getRegest).mockResolvedValue(
    recorded(
      ["requested", "granted"].map((label, index) => ({
        source: `fictional-thread#${String(index + 1)}`,
        statements: [claim(label)],
      })),
    ),
  );
  await render();
  const lines = [...host.querySelectorAll("[data-statements]")];
  expect(lines.map((line) => line.textContent.includes("requested"))).toEqual([true, false]);
  expect(lines.map((line) => line.textContent.includes("granted"))).toEqual([false, true]);
  expect(occurrences("cleric.")).toBe(1);
  expect([...host.querySelectorAll("a")].map((link) => link.textContent)).toEqual(
    expect.arrayContaining(["Result 1", "Result 2"]),
  );
});

it("names the graph's parts by their part facts and shows graph-only text once", async () => {
  // Spec: IM-DOCUMENTS, 5 Nov ("purely on the ttl") and #202 step 8: the text and its parts come from the graph,
  // named by its part facts; the graph's keys never show.
  const extra = "Projection-only text.",
    text = `${DOCUMENT.fullText}
${extra}`;
  const [head, subentry] = SOURCES;
  if (head === undefined || subentry === undefined) throw new Error("fictional sources missing");
  const sources: RegestSource[] = [
    { key: "urn:whole", text, start: 0, end: text.length, parents: [], kind: null, ordinal: null },
    { ...head, parents: ["urn:whole"], kind: "opening" },
    { ...subentry, parents: ["urn:whole"], kind: "clause", ordinal: 7 },
    {
      key: "urn:extra",
      text: extra,
      start: DOCUMENT.fullText.length + 1,
      end: text.length,
      parents: ["urn:whole"],
      kind: "ending",
      ordinal: null,
    },
  ];
  vi.mocked(getRegest).mockResolvedValue(recorded([{ source: "thread#4", statements: [claim("in")] }], sources));
  await render();
  expect(host.textContent).not.toContain("urn:");
  expect(host.textContent).toContain("Opening");
  expect(host.textContent).toContain("Clause 7");
  expect(occurrences(extra)).toBe(1);
  expect(host.querySelectorAll("[data-statements]")).toHaveLength(1);
});

// Spec: O-1, "two blocks linked both ways" (AB-6): pointing at a statement highlights its words; clicking
// its words chooses the statement.
it("leads from a statement to its words and from the words back to the statement", async () => {
  withClaim();
  await render();
  const line = host.querySelector("[data-statements]");
  // React reads entering and leaving from mouseover and mouseout.
  await act(async () => {
    line?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
    await Promise.resolve();
  });
  expect([...host.querySelectorAll(".app-evidence-highlighted")].map((words) => words.textContent).join("")).toContain(
    "Sonstwo",
  );
  await act(async () => {
    line?.dispatchEvent(new MouseEvent("mouseout", { bubbles: true, relatedTarget: document.body }));
    await Promise.resolve();
  });
  expect(host.querySelector(".app-evidence-highlighted")).toBeNull();

  const words = host.querySelector("[data-evidence-at]");
  await act(async () => {
    words?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await Promise.resolve();
  });
  expect(host.querySelector("[data-statements]")?.className).toContain("app-evidence-focused");
});

// Spec: R1-01, R1-02 (O-1 round 1): the link works from the keyboard both ways. A statement's button
// keeps its words highlighted, shows it pressed and offers to ask about its result; Enter on the words
// keeps their statement; Escape lets go.
it("follows the link from the keyboard both ways, and offers to ask about a kept statement", async () => {
  withClaim();
  await render();
  const keep = () => host.querySelector("[data-statements] button[aria-pressed]");
  expect(keep()?.getAttribute("aria-pressed")).toBe("false");
  expect(host.textContent).not.toContain("asks about thread#4");

  await act(async () => {
    keep()?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await Promise.resolve();
  });
  expect(keep()?.getAttribute("aria-pressed")).toBe("true");
  expect([...host.querySelectorAll(".app-evidence-highlighted")].map((words) => words.textContent).join("")).toContain(
    "Asks for a benefice",
  );
  expect(host.textContent).toContain("asks about thread#4");

  await act(async () => {
    keep()?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await Promise.resolve();
  });
  expect(keep()?.getAttribute("aria-pressed")).toBe("false");

  const words = host.querySelector("[data-evidence-at][tabindex='0']");
  await act(async () => {
    words?.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await Promise.resolve();
  });
  expect(keep()?.getAttribute("aria-pressed")).toBe("true");
});

// Spec: P-B, O-1: a document nothing was added to shows its text alone, with no empty heading or hint;
// the header's start action is where work on it begins.
it("shows only the text when nothing was added", async () => {
  await render();
  expect(occurrences("cleric.")).toBe(1);
  expect(host.textContent).not.toContain("Annotations");
  expect(host.textContent).not.toContain("Statements");
});

// Spec: W-15: a merged set is edited in place; the editor's own close (which asks the draft guard
// first, AnnotationSetEdit.test.ts) shows the text with the set again.
it("edits a merged set in place and shows it again once the editor closes", async () => {
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([merged("a")]);
  await render();
  await act(async () => {
    button("Edit")?.click();
    await Promise.resolve();
  });
  expect(host.textContent).toContain(`span editor on ${SET_ITEM}@${"a".repeat(40)}`);
  expect(button("Edit")).toBeUndefined();
  await act(async () => {
    button(`span editor on ${SET_ITEM}@${"a".repeat(40)}`)?.click();
    await Promise.resolve();
  });
  expect(button("Edit")).toBeDefined();
  expect(occurrences("cleric.")).toBe(1);
});

// Spec: Sol S4: a refresh that brings a newer version of the set keeps the open editor, on the
// version its unsaved edits are based on; the save then meets the newer one in its review.
it("keeps an open editor, and its version, when a refresh brings a newer version", async () => {
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([merged("a")]);
  await render();
  await act(async () => {
    button("Edit")?.click();
    await Promise.resolve();
  });

  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([merged("c")]);
  activity = "a Thread about the document moved";
  await render();
  expect(listDocumentAnnotationSets).toHaveBeenCalledTimes(2);
  expect(host.textContent).toContain(`span editor on ${SET_ITEM}@${"a".repeat(40)}`);
  // Spec: Sol S6: chat asks about the version on screen, not the newer one.
  expect(host.textContent).toContain(`asks about ${SET_ITEM}@${"a".repeat(40)}`);
});
