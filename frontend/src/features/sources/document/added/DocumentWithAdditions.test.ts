// @vitest-environment happy-dom
import { act, createElement, StrictMode, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../../../i18n";
import { listDocumentAnnotationSets } from "../../../../api/content/documentAnnotationsApi";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import { listDocumentResults } from "../../../../api/knowledgeData/knowledgeDataApi";
import type { InstanceStatement } from "../../../../api/knowledgeData/knowledgeDataDecoders";
import { getRegest, type RecordedRegest, type RegestSource } from "../../../../api/knowledgeData/regestApi";
import { ALLOWED, refused } from "../../../../api/access/decisionFixtures";
import { listWorkflows, type WorkflowSummary } from "../../../../api/content/workflowsApi";
import { listHtmlPages, type HtmlPage } from "../../../../api/threads/htmlPagesApi";
import { readStartAutomaticHost } from "../../../../api/threads/threadHostingApi";
import { readThread } from "../../../../api/threads/threadsApi";
import type { ThreadOverview } from "../../../../api/threads/threadDecoders";
import { runOnOwnConnector } from "../../../threads/hosting/automaticHosting";
import { startPresentation } from "../../../threads/prepare/startCommands";
import { chosenProjectDecision } from "../../../../projects/projectContext";
import { setStoredString } from "../../../../shared/storage/storedString";
import { proposalPath } from "../../../knowledgeData";
import DocumentWithAdditions from "./DocumentWithAdditions";

vi.mock("../../../../api/content/documentAnnotationsApi", async (original) => ({ ...await original(), listDocumentAnnotationSets: vi.fn() }));
vi.mock("../../../../api/knowledgeData/knowledgeDataApi", async (original) => ({ ...await original(), listDocumentResults: vi.fn() }));
vi.mock("../../../../api/knowledgeData/regestApi", () => ({ getRegest: vi.fn() }));
vi.mock("../../../threads/data/useProjectThreads", () => ({ useProjectThreads: () => ({ state: { status: "loaded", value: [] } }) }));
vi.mock("../../../threads/live/threadLiveContext", () => ({ useLiveThread: () => undefined }));
vi.mock("../../../../api/threads/threadHostingApi", async (original) => ({ ...await original(), readStartAutomaticHost: vi.fn() }));
vi.mock("../../../../api/threads/threadsApi", async (original) => ({ ...await original(), readThread: vi.fn() }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }), chosenProjectDecision: vi.fn() }));
// Labels and terms are named by their owners; here by their keys and local names.
vi.mock("../../../annotation/useLabelListNames", () => ({ useLabelListNames: () => null }));
vi.mock("../../../ontology/terms/termNames", () => ({
  useTermCards: () => null,
  useTermCardsByCommit: (_project: string | null, commits: readonly string[]) => new Map(commits.map((commit) => [commit, null])),
  useTermName: (iri: string) => iri.split("#").at(-1),
  termName: (iri: string) => iri.split("#").at(-1),
}));
// The project binds no view profile (AB-5): every row shows.
vi.mock("../../../../api/content/itemsApi", async (original) => ({ ...await original(), getRoleItem: vi.fn().mockRejectedValue(new Error("no role bound")) }));
vi.mock("../../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children), useWorkspace: () => workspace }));
const workspace = { open: vi.fn() };
// The project's presentation (IM-DOCUMENTS "Use Daniel's viewer itself"): its Workflow, its pages, its start.
vi.mock("../../../../api/content/workflowsApi", async (original) => ({ ...await original(), listWorkflows: vi.fn() }));
vi.mock("../../../../api/threads/htmlPagesApi", async (original) => ({ ...await original(), listHtmlPages: vi.fn() }));
vi.mock("../../../threads/prepare/startCommands", () => ({ startPresentation: vi.fn() }));
vi.mock("../../../threads/hosting/automaticHosting", () => ({ runOnOwnConnector: vi.fn() }));
vi.mock("../../../../theme/themeContext", () => ({ useTheme: () => ({ theme: "light" }) }));
vi.mock("./AnnotationSetEdit", () => ({ default: ({ reference, onClose }: { reference: string; onClose: () => void }) => createElement("button", { type: "button", onClick: onClose }, `span editor on ${reference}`) }));
// What the project's live Threads say about the document: a change makes the page read again.
let activity = "first";
vi.mock("./documentActivity", () => ({ documentActivity: () => activity }));
vi.mock("../../../chatReferences", () => ({ SelectionToChat: ({ children }: { children: unknown }) => children, AskInChatButton: ({ subject }: { subject: { reference: string } }) => createElement("span", null, `asks about ${subject.reference}`) }));

// A fictional register entry; no real person or source.
const HEAD = "Ortwin Fabelmann, cleric.";
const SUBENTRY = "1. Asks for a benefice in Sonstwo; granted.";
const DOCUMENT: SourceDocument = {
  ref: { documentId: "01a18493-0000-7000-8000-000000000002", version: "d".repeat(40) },
  corpusId: "fictional-corpus",
  key: "1/1",
  metadata: {},
  fullText: `${HEAD}\n${SUBENTRY}`,
  segments: [
    { segmentPath: "head", segmentType: "head", text: HEAD, start: 0, end: HEAD.length },
    { segmentPath: "subentry.1", segmentType: "subentry", text: SUBENTRY, start: HEAD.length + 1, end: HEAD.length + 1 + SUBENTRY.length },
  ],
};
const SHOWN = `${DOCUMENT.ref.documentId}@${DOCUMENT.ref.version}`;
const SET_ITEM = "01a18493-0000-7000-8000-000000000001";
/** A merged content set at the blob `blob` repeated. */
const merged = (blob: string) => ({
  reference: `${SET_ITEM}@${blob.repeat(40)}`, name: "Annotations of a fictional entry", state: "merged" as const, changeSetId: null, origin: [],
  annotationSet: { output_kind: "annotations" as const, document: SHOWN, label_list: `labels@${"b".repeat(40)}`, annotations: [] },
});
// The graph's sources: the text once, with opaque keys; the regest reads them, never shows them.
const SOURCES: RegestSource[] = DOCUMENT.segments.map((segment) => ({ key: `urn:source:${segment.segmentPath}`, text: segment.text, start: segment.start, end: segment.end, parents: [], kind: null, ordinal: null }));
const EMPTY: RecordedRegest = { sources: SOURCES, results: [], anchors: new Map() };
const TERMS = "https://example.invalid/fictional#";
const START = HEAD.length + 4, END = HEAD.length + 34;
const claim = (property: string, number = 1): InstanceStatement => ({
  number, iri: `https://dmw.example.invalid/id/statements/${String(number)}`, note: "",
  triples: [`<${TERMS}petition> <${TERMS}${property}> <${TERMS}Sonstwo> .`],
  evidence: [{ segment: SHOWN, segmentIri: "urn:source:subentry.1", start: START, end: END, quote: SUBENTRY.slice(3, 33) }],
});
const MODEL = `fictional-model@${"c".repeat(40)}`;
const recorded = (results: { source: string; statements: InstanceStatement[] }[], sources = SOURCES): RecordedRegest => ({
  sources, results: results.map((result) => ({ ...result, model: MODEL, accepted: true, acceptedAt: "2026-11-05T12:00:00Z" })),
  anchors: new Map(results.flatMap((result) => result.statements.map((statement) => [`${result.source}#${String(statement.number)}`, [{ target: "urn:target", source: "urn:source:subentry.1", start: START, end: END, quote: null, status: "placed" as const }]] as const))),
});
const ACCEPTED = recorded([{ source: "thread#4", statements: [claim("in")] }]);
function withClaim() {
  vi.mocked(getRegest).mockResolvedValue(ACCEPTED);
  vi.mocked(listDocumentResults).mockResolvedValue([{ source: "thread#4", iri: "", state: "accepted", kind: "instance_data", document: "another@version", labelList: null, statements: 1, generation: "human_review", recordedAt: "2026-11-05T12:00:00Z", review: null, annotationSet: null }]);
}
let host: HTMLDivElement;
let root: Root;

/** `strict`: under StrictMode, whose replayed effects a start by itself must survive. */
async function render(strict = false) {
  const view = createElement(MemoryRouter, null, createElement(DocumentWithAdditions, { projectId: "project", document: DOCUMENT }));
  await act(async () => {
    root.render(strict ? createElement(StrictMode, null, view) : view);
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
}
const button = (text: string) => [...host.querySelectorAll("button")].find((each) => each.textContent === text);
// Counted without the label tags of the bars drawn under the text (Johannes, 4 Nov 10:46: statements' spans as bars).
const occurrences = (text: string) => {
  const copy = host.cloneNode(true) as HTMLElement;
  copy.querySelectorAll("[data-annotation-source] ~ span.select-none").forEach((tag) => { tag.remove(); });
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
  vi.mocked(listWorkflows).mockResolvedValue({ version: "content@v", workflows: [] });
  vi.mocked(listHtmlPages).mockResolvedValue([]);
  window.localStorage.clear();
  vi.mocked(startPresentation).mockReset();
  vi.mocked(runOnOwnConnector).mockReset();
  vi.mocked(readStartAutomaticHost).mockResolvedValue({ connectorId: "connector", route: null, settings: null });
  vi.mocked(startPresentation).mockResolvedValue(STARTED);
  vi.mocked(readThread).mockResolvedValue(runIn("working"));
  setStoredString("dmw.documents.regestView", null);
  workspace.open.mockClear();
  activity = "first";
});
afterEach(() => { act(() => { root.unmount(); }); host.remove(); });

// Spec: R5/Johannes, 6 Nov: Daniel's entity layer starts off; factoid bars always remain.
it("hides only entity annotations until their readability checkbox is switched on", async () => {
  withClaim();
  const set = merged("a");
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([{ ...set, annotationSet: { ...set.annotationSet,
    annotations: [{ segment: `${SHOWN}#head`, start: 0, end: 6, quote: "Ortwin", label: "person", note: "Fictional entity note" }],
  } }]);
  await render();
  expect(host.textContent).not.toContain("Fictional entity note");
  const toggle = host.querySelector<HTMLInputElement>('input[type="checkbox"]');
  expect(toggle?.closest("label")?.textContent).toBe("Entity annotations");
  expect(host.querySelector("[data-evidence-at]")).not.toBeNull();
  act(() => { toggle?.click(); });
  expect(host.textContent).toContain("Fictional entity note");
  expect(host.querySelector("[data-evidence-at]")).not.toBeNull();
  act(() => { toggle?.click(); });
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
  act(() => { button("Details")?.click(); });
  expect(host.textContent).not.toContain(anchor);
  act(() => { button("Technical")?.click(); });
  expect(host.textContent).toContain(anchor);
  act(() => { button("Essentials")?.click(); });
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
  vi.mocked(getRegest).mockResolvedValue(recorded(["requested", "granted"].map((label) => ({ source: label, statements: [claim(label)] }))));
  await render();
  const lines = [...host.querySelectorAll("[data-statements]")];
  expect(lines.map((line) => line.textContent.includes("requested"))).toEqual([true, false]);
  expect(lines.map((line) => line.textContent.includes("granted"))).toEqual([false, true]);
  expect(occurrences("cleric.")).toBe(1);
  expect([...host.querySelectorAll("a")].map((link) => link.textContent)).toEqual(expect.arrayContaining(["Result 1", "Result 2"]));
});

it("names the graph's parts by their part facts and shows graph-only text once", async () => {
  // Spec: IM-DOCUMENTS, 5 Nov ("purely on the ttl") and #202 step 8: the text and its parts come from the graph,
  // named by its part facts; the graph's keys never show.
  const extra = "Projection-only text.", text = `${DOCUMENT.fullText}
${extra}`;
  const [head, subentry] = SOURCES;
  if (head === undefined || subentry === undefined) throw new Error("fictional sources missing");
  const sources: RegestSource[] = [
    { key: "urn:whole", text, start: 0, end: text.length, parents: [], kind: null, ordinal: null },
    { ...head, parents: ["urn:whole"], kind: "opening" },
    { ...subentry, parents: ["urn:whole"], kind: "clause", ordinal: 7 },
    { key: "urn:extra", text: extra, start: DOCUMENT.fullText.length + 1, end: text.length, parents: ["urn:whole"], kind: "ending", ordinal: null },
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
  await act(async () => { line?.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })); await Promise.resolve(); });
  expect([...host.querySelectorAll(".app-evidence-highlighted")].map((words) => words.textContent).join("")).toContain("Sonstwo");
  await act(async () => { line?.dispatchEvent(new MouseEvent("mouseout", { bubbles: true, relatedTarget: document.body })); await Promise.resolve(); });
  expect(host.querySelector(".app-evidence-highlighted")).toBeNull();

  const words = host.querySelector("[data-evidence-at]");
  await act(async () => { words?.dispatchEvent(new MouseEvent("click", { bubbles: true })); await Promise.resolve(); });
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

  await act(async () => { keep()?.dispatchEvent(new MouseEvent("click", { bubbles: true })); await Promise.resolve(); });
  expect(keep()?.getAttribute("aria-pressed")).toBe("true");
  expect([...host.querySelectorAll(".app-evidence-highlighted")].map((words) => words.textContent).join("")).toContain("Asks for a benefice");
  expect(host.textContent).toContain("asks about thread#4");

  await act(async () => { keep()?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); await Promise.resolve(); });
  expect(keep()?.getAttribute("aria-pressed")).toBe("false");

  const words = host.querySelector("[data-evidence-at][tabindex='0']");
  await act(async () => { words?.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })); await Promise.resolve(); });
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
  await act(async () => { button("Edit")?.click(); await Promise.resolve(); });
  expect(host.textContent).toContain(`span editor on ${SET_ITEM}@${"a".repeat(40)}`);
  expect(button("Edit")).toBeUndefined();
  await act(async () => { button(`span editor on ${SET_ITEM}@${"a".repeat(40)}`)?.click(); await Promise.resolve(); });
  expect(button("Edit")).toBeDefined();
  expect(occurrences("cleric.")).toBe(1);
});

// Spec: Sol S4: a refresh that brings a newer version of the set keeps the open editor, on the
// version its unsaved edits are based on; the save then meets the newer one in its review.
it("keeps an open editor, and its version, when a refresh brings a newer version", async () => {
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([merged("a")]);
  await render();
  await act(async () => { button("Edit")?.click(); await Promise.resolve(); });

  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([merged("c")]);
  activity = "a Thread about the document moved";
  await render();
  expect(listDocumentAnnotationSets).toHaveBeenCalledTimes(2);
  expect(host.textContent).toContain(`span editor on ${SET_ITEM}@${"a".repeat(40)}`);
  // Spec: Sol S6: chat asks about the version on screen, not the newer one.
  expect(host.textContent).toContain(`asks about ${SET_ITEM}@${"a".repeat(40)}`);
});

// A project whose Workflow presents documents, and pages it rendered; fictional throughout.
const PRESENTER_ITEM = "01a18493-0000-7000-8000-0000000000aa";
const PRESENTER = { reference: `${PRESENTER_ITEM}@${"e".repeat(40)}`, purpose: "present_documents" } as unknown as WorkflowSummary;
const OTHER_WORKFLOW = { reference: `01a18493-0000-7000-8000-0000000000bb@${"e".repeat(40)}`, purpose: null } as unknown as WorkflowSummary;
const page = (subject: string, entryNumber: number, workflow = `${PRESENTER_ITEM}@${"9".repeat(40)}`): HtmlPage => ({
  threadId: `page-thread-${String(entryNumber)}`, entryNumber, title: "Fictional regest", contentVersion: `content@${"f".repeat(40)}`, workflow, subject, recordedAt: "2026-11-23T10:00:00Z",
});
const frame = () => host.querySelector("iframe");
const STARTED = { threadId: "new-thread", lastEntryNumber: 1 } as Awaited<ReturnType<typeof startPresentation>>;
const REPLACEMENT = { threadId: "replacement", lastEntryNumber: 1 } as Awaited<ReturnType<typeof startPresentation>>;
const runIn = (status: string) => ({ threadId: "new-thread", lastEntryNumber: 2, projection: { display_status: status, open_human_step: null } }) as unknown as ThreadOverview;
const startKeys = () => vi.mocked(startPresentation).mock.calls.map(([, , key]) => key);
const dueKey = (acceptedAt: string) => `due.${PRESENTER_ITEM}.${String(Date.parse(acceptedAt))}`;
function presenting(pages: HtmlPage[]) {
  vi.mocked(listWorkflows).mockResolvedValue({ version: "content@v", workflows: [OTHER_WORKFLOW, PRESENTER] });
  vi.mocked(listHtmlPages).mockResolvedValue(pages);
}

// Spec: IM-DOCUMENTS "Use Daniel's viewer itself" (23 Nov): the project's own page for the version shown comes first.
it("shows the project's page for exactly the version shown, sandboxed, in place of DMW's own view", async () => {
  withClaim();
  presenting([page(`${DOCUMENT.ref.documentId}@${"0".repeat(40)}`, 9), page(SHOWN, 8, `01a18493-0000-7000-8000-0000000000bb@${"e".repeat(40)}`), page(SHOWN, 3)]);
  await render();
  expect(frame()?.getAttribute("src")).toMatch(/\/threads\/page-thread-3\/entries\/3\/html-page$/);
  expect(frame()?.getAttribute("sandbox")).toBe("allow-scripts");
  expect(host.querySelector("[data-evidence-at]")).toBeNull();
  expect(button("Render again")).toBeDefined();
});

// Spec: IM-DOCUMENTS "There by default" (Johannes, 23 Nov 20:13): no click on Render. The due state's own key
// makes the server's start return the Run it already made, so nothing here counts attempts.
it("renders the page by itself under the due state's key and shows it once the Run it returned has ended", async () => {
  withClaim();
  presenting([page(`${DOCUMENT.ref.documentId}@${"0".repeat(40)}`, 9)]);
  vi.mocked(listHtmlPages).mockImplementation(() => Promise.resolve(vi.mocked(startPresentation).mock.calls.length > 0 ? [page(SHOWN, 7)] : []));
  vi.mocked(readThread).mockResolvedValue(runIn("done"));
  await render(true);
  await render(true);
  expect(startKeys()).toEqual([dueKey("2026-11-05T12:00:00Z")]);
  expect(vi.mocked(runOnOwnConnector)).toHaveBeenCalledWith("new-thread");
  expect(frame()?.getAttribute("src")).toMatch(/\/entries\/7\/html-page$/);
});

it("sends no other key after a remount or the span editor's round trip", async () => {
  withClaim();
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([merged("a")]);
  presenting([]);
  await render(true);
  await act(async () => { button("Edit")?.click(); await Promise.resolve(); });
  await act(async () => { button(`span editor on ${SET_ITEM}@${"a".repeat(40)}`)?.click(); await Promise.resolve(); });
  await render(true);
  act(() => { root.unmount(); });
  root = createRoot(host);
  await render(true);
  expect(new Set(startKeys())).toEqual(new Set([dueKey("2026-11-05T12:00:00Z")]));
});

it("renders by itself when a result was accepted after the page, and not when the page is newer", async () => {
  withClaim();
  presenting([{ ...page(SHOWN, 3), recordedAt: "2026-11-01T10:00:00Z" }]);
  await render();
  expect(frame()).not.toBeNull();
  expect(startKeys()).toEqual([dueKey("2026-11-05T12:00:00Z")]);
  act(() => { root.unmount(); });
  root = createRoot(host);
  vi.mocked(startPresentation).mockClear();
  presenting([page(SHOWN, 3)]);
  await render();
  expect(vi.mocked(startPresentation)).not.toHaveBeenCalled();
});

it("shows why a start was refused, and Try again sends the same key", async () => {
  withClaim();
  presenting([]);
  vi.mocked(startPresentation).mockRejectedValueOnce(new Error("refused"));
  await render();
  expect(host.querySelector("[role='alert']")).not.toBeNull();
  await act(async () => { button("Try again")?.click(); await Promise.resolve(); await Promise.resolve(); });
  expect(startKeys()).toEqual([dueKey("2026-11-05T12:00:00Z"), dueKey("2026-11-05T12:00:00Z")]);
});

it("shows a failed Run with Try again, which starts one replacement under its own key", async () => {
  withClaim();
  presenting([]);
  vi.mocked(readThread).mockResolvedValue(runIn("failed"));
  await render();
  await act(async () => { button("Try again")?.click(); await Promise.resolve(); await Promise.resolve(); });
  expect(startKeys()).toEqual([dueKey("2026-11-05T12:00:00Z"), "retry.new-thread"]);
});

it("offers no start before the document's results are read, and starts nothing", async () => {
  presenting([]);
  vi.mocked(getRegest).mockReturnValue(new Promise(() => undefined));
  await render();
  expect(button("Render the project's page")).toBeUndefined();
  expect(vi.mocked(startPresentation)).not.toHaveBeenCalled();
});

it("follows a failed Run's replacement again after a remount, under the same keys", async () => {
  withClaim();
  presenting([]);
  vi.mocked(startPresentation).mockImplementation((_project, _shown, key) => Promise.resolve(key.startsWith("retry.") ? REPLACEMENT : STARTED));
  vi.mocked(readThread).mockImplementation((id) => Promise.resolve(id === "new-thread" ? runIn("failed") : { ...runIn("working"), threadId: id }));
  await render();
  await act(async () => { button("Try again")?.click(); await Promise.resolve(); await Promise.resolve(); });
  act(() => { root.unmount(); });
  root = createRoot(host);
  vi.mocked(readThread).mockClear();
  await render();
  const due = dueKey("2026-11-05T12:00:00Z");
  expect(startKeys()).toEqual([due, "retry.new-thread", due, "retry.new-thread"]);
  expect(vi.mocked(readThread).mock.calls.map(([id]) => id)).toContain("replacement");
  expect(button("Try again")).toBeUndefined();
});

it("keeps the refused request's own key for Try again while an earlier Run is followed", async () => {
  withClaim();
  presenting([]);
  await render();
  vi.mocked(getRegest).mockResolvedValue({ ...ACCEPTED, results: ACCEPTED.results.map((result) => ({ ...result, acceptedAt: "2026-11-20T12:00:00Z" })) });
  vi.mocked(startPresentation).mockRejectedValueOnce(new Error("refused"));
  activity = "an acceptance moved";
  await render();
  await act(async () => { button("Try again")?.click(); await Promise.resolve(); await Promise.resolve(); });
  const newer = dueKey("2026-11-20T12:00:00Z");
  expect(startKeys()).toEqual([dueKey("2026-11-05T12:00:00Z"), newer, newer]);
});

it("says when its Run can't be read, and when it was saved for a connector choice", async () => {
  withClaim();
  presenting([]);
  vi.mocked(readThread).mockRejectedValue(new Error("unreadable"));
  await render();
  expect(host.querySelector("[role='alert']")).not.toBeNull();
  act(() => { root.unmount(); });
  root = createRoot(host);
  vi.mocked(readThread).mockResolvedValue(runIn("working"));
  vi.mocked(runOnOwnConnector).mockResolvedValue(false);
  await render();
  expect(host.textContent).toContain("Saved; open its Run to choose where it runs.");
});

it("says its Run ended without a page only once the page was read again after it ended", async () => {
  withClaim();
  presenting([]);
  let read: (pages: HtmlPage[]) => void = () => undefined;
  vi.mocked(listHtmlPages).mockResolvedValueOnce([]).mockReturnValue(new Promise((resolve) => { read = resolve; }));
  vi.mocked(readThread).mockResolvedValue(runIn("done"));
  await render();
  expect(host.textContent).not.toContain("The Run ended without a page.");
  await act(async () => { read([]); await Promise.resolve(); await Promise.resolve(); });
  expect(host.textContent).toContain("The Run ended without a page.");
});

it("says why when hosting would ask where to run it, and starts nothing, also over an older page", async () => {
  withClaim();
  presenting([{ ...page(SHOWN, 3), recordedAt: "2026-11-01T10:00:00Z" }]);
  vi.mocked(readStartAutomaticHost).mockResolvedValue(null);
  await render();
  expect(vi.mocked(startPresentation)).not.toHaveBeenCalled();
  expect(host.textContent).toContain("Choose a connector or route to render the page.");
  expect(frame()).not.toBeNull();
});

it("says why there is no page to a reader who may not render it, and starts nothing", async () => {
  withClaim();
  vi.mocked(chosenProjectDecision).mockReturnValue(refused());
  presenting([]);
  await render();
  expect(vi.mocked(startPresentation)).not.toHaveBeenCalled();
  expect(host.textContent).toContain("You may not render the project's page.");
});

it("lets a reader who may not propose read the page, without Render", async () => {
  withClaim();
  vi.mocked(chosenProjectDecision).mockReturnValue(refused());
  presenting([page(SHOWN, 3)]);
  await render();
  expect(frame()).not.toBeNull();
  expect(button("Render again")).toBeUndefined();
});

it("keeps the choice of DMW's own view when the page opens again, and switches back", async () => {
  withClaim();
  presenting([page(SHOWN, 3)]);
  await render();
  act(() => { button("DMW's view")?.click(); });
  expect(frame()).toBeNull();
  expect(host.querySelector("[data-evidence-at]")).not.toBeNull();
  act(() => { root.unmount(); });
  root = createRoot(host);
  await render();
  expect(frame()).toBeNull();
  act(() => { button("The project's page")?.click(); });
  expect(frame()).not.toBeNull();
});

it("shows the newly rendered page once a Thread about the document moved", async () => {
  withClaim();
  presenting([page(SHOWN, 3)]);
  await render();
  vi.mocked(listHtmlPages).mockResolvedValue([page(SHOWN, 7), page(SHOWN, 3)]);
  activity = "second";
  await render();
  expect(frame()?.getAttribute("src")).toMatch(/\/entries\/7\/html-page$/);
});

// Spec: the page runs in an opaque origin; what it posts opens only app routes, and only from its own frame.
it("opens a statement's result only for a statement the document shows, posted by its own frame", async () => {
  withClaim();
  presenting([page(SHOWN, 3)]);
  await render();
  const own = frame()?.contentWindow ?? null;
  const post = (data: unknown, source: Window | null = own, origin = "null") => {
    act(() => { window.dispatchEvent(new MessageEvent("message", { data, source, origin })); });
  };
  post({ type: "dmw-statement", iri: "https://dmw.example.invalid/id/statements/99" });
  post({ type: "dmw-statement", iri: claim("in").iri }, window);
  post({ type: "dmw-statement", iri: claim("in").iri }, own, "https://elsewhere.example.invalid");
  post({ type: "navigate", url: "https://elsewhere.example.invalid" });
  expect(workspace.open).not.toHaveBeenCalled();
  post({ type: "dmw-statement", iri: claim("in").iri });
  expect(workspace.open).toHaveBeenCalledWith(proposalPath("thread#4"), { placement: "beside" });
});

// Review R4: the project's page does not depend on DMW's own reads.
it("shows the project's page even when DMW's own view can't be read", async () => {
  vi.mocked(getRegest).mockRejectedValue(new Error("projection unavailable"));
  presenting([page(SHOWN, 3)]);
  await render();
  expect(frame()).not.toBeNull();
});

// Review R1: once the frame has left the page DMW chose, nothing in it is listened to.
it("opens nothing for a document the frame navigated to after the chosen page", async () => {
  withClaim();
  presenting([page(SHOWN, 3)]);
  await render();
  const own = frame()?.contentWindow ?? null;
  act(() => { frame()?.dispatchEvent(new Event("load")); });
  act(() => { frame()?.dispatchEvent(new Event("load")); });
  act(() => { window.dispatchEvent(new MessageEvent("message", { data: { type: "dmw-statement", iri: claim("in").iri }, source: own, origin: "null" })); });
  expect(workspace.open).not.toHaveBeenCalled();
});
