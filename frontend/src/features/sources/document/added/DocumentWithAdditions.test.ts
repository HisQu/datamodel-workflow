// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../../../i18n";
import { listDocumentAnnotationSets } from "../../../../api/content/documentAnnotationsApi";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import { listDocumentResults } from "../../../../api/knowledgeData/knowledgeDataApi";
import { getRegest, type RegestView } from "../../../../api/knowledgeData/regestApi";
import { ALLOWED } from "../../../../api/access/decisionFixtures";
import { chosenProjectDecision } from "../../../../projects/projectContext";
import { RDF_TYPE } from "../../../../shared/rdf/nTriples";
import { setStoredString } from "../../../../shared/storage/storedString";
import DocumentWithAdditions from "./DocumentWithAdditions";

vi.mock("../../../../api/content/documentAnnotationsApi", async (original) => ({ ...await original(), listDocumentAnnotationSets: vi.fn() }));
vi.mock("../../../../api/knowledgeData/knowledgeDataApi", async (original) => ({ ...await original(), listDocumentResults: vi.fn() }));
vi.mock("../../../../api/knowledgeData/regestApi", () => ({ getRegest: vi.fn() }));
vi.mock("../../../threads/live/threadLiveContext", () => ({ useLiveProject: () => null }));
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
vi.mock("../../../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children) }));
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
const EMPTY: RegestView = {
  sources: DOCUMENT.segments.map((segment) => ({ key: segment.segmentPath, text: segment.text, start: segment.start, end: segment.end, parents: [] })),
  nodes: [], relations: [], triples: [], labels: [],
};
const ACCEPTED: RegestView = { ...EMPTY,
  nodes: [{ key: "thread#4#1", roles: ["statement"], classes: ["https://example.invalid/Claim"], label: "Petition", anchors: [{ target: "target", source: "subentry.1", start: HEAD.length + 4, end: HEAD.length + 34, quote: null, status: "placed" }], members: [{ subject: { value: "https://example.invalid/petition" }, predicate: { value: "https://example.invalid/in" }, object: { value: "https://example.invalid/place" } }] }],
  labels: [["https://example.invalid/in", "in"], ["https://example.invalid/place", "Sonstwo"]],
};
function withClaim() {
  vi.mocked(getRegest).mockResolvedValue({ views: [{ source: "thread#4", view: ACCEPTED }] });
  vi.mocked(listDocumentResults).mockResolvedValue([{ source: "thread#4", iri: "", state: "accepted", kind: "instance_data", document: "another@version", labelList: null, statements: 1, generation: "human_review", recordedAt: "2026-11-05T12:00:00Z", review: null, annotationSet: null }]);
}
let host: HTMLDivElement;
let root: Root;

async function render() {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(DocumentWithAdditions, { projectId: "project", document: DOCUMENT })));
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
  vi.mocked(getRegest).mockResolvedValue({ views: [{ source: null, view: EMPTY }] });
  vi.mocked(chosenProjectDecision).mockReturnValue(ALLOWED);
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

// Spec: Daniel levels 19–27 and more: Essentials hides relations, Details shows them, Technical
// adds identities/anchor positions; opening one item at Essentials never changes the saved level.
it("uses the saved level, opens one item's details, and exposes technical projection facts only on request", async () => {
  setStoredString("dmw.regest.detailLevel", "essentials");
  const claim = ACCEPTED.nodes[0];
  if (claim === undefined) throw new Error("fictional claim missing");
  vi.mocked(getRegest).mockResolvedValue({ views: [{ source: "thread#4", view: { ...ACCEPTED,
    nodes: [claim, { ...claim, key: "other-claim", anchors: [] }],
    relations: [{ source: claim.key, predicate: "urn:supports", target: "other-claim", label: "supports" }],
  } }] });
  await render();
  expect(host.querySelector("[data-statements]")?.textContent).not.toContain("supports");
  expect(host.querySelector("[data-statements]")?.textContent).toContain("Sonstwo");
  expect(host.textContent).not.toContain("thread#4#1");
  const more = host.querySelector('[data-statements] button[aria-expanded]');
  act(() => { more?.dispatchEvent(new MouseEvent("click", { bubbles: true })); });
  expect(host.querySelector("[data-statements]")?.textContent).toContain("supports");
  expect(more?.getAttribute("aria-expanded")).toBe("true");
  expect(host.textContent).not.toContain("thread#4#1");
  expect(window.localStorage.getItem("dmw.regest.detailLevel")).toBe("essentials");
  act(() => { button("Details")?.click(); });
  expect(host.querySelector("[data-statements]")?.textContent).toContain("supports");
  expect(host.textContent).not.toContain("https://example.invalid/Claim");
  act(() => { button("Technical")?.click(); });
  expect(host.textContent).toContain("thread#4#1");
  expect(host.textContent).toContain("https://example.invalid/Claim");
  expect(host.textContent).toContain(`${String(HEAD.length + 4)}–${String(HEAD.length + 34)}`);
  act(() => { button("Essentials")?.click(); });
  expect(host.textContent).not.toContain("https://example.invalid/Claim");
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
  expect(lines[0]?.textContent).toContain("#1 Petition");
  expect(lines[0]?.textContent).toContain("in");
  expect(host.querySelector("q, blockquote")).toBeNull();
  // Usability round 5 (4 Nov), P3: "'Statements · Open' doesn't say where it leads"; a link says where it leads (IM-THREAD).
  expect([...host.querySelectorAll("a")].map((link) => link.textContent)).toContain("Open their result");
});

it("keeps each result's pinned wording while showing their shared source text once", async () => {
  // Spec: R4-R1-02/04: exact selected result keys and vocabulary contexts come from D.
  const first = ACCEPTED.nodes[0];
  if (first === undefined) throw new Error("fictional claim missing");
  vi.mocked(getRegest).mockResolvedValue({ views: ["requested", "granted"].map((label) => ({ source: label, view: { ...ACCEPTED, nodes: [{ ...first, key: label }], labels: [["https://example.invalid/in", label]] } })) });
  await render();
  const lines = [...host.querySelectorAll("[data-statements]")];
  expect(lines.map((line) => line.textContent.includes("requested"))).toEqual([true, false]);
  expect(lines.map((line) => line.textContent.includes("granted"))).toEqual([false, true]);
  expect(occurrences("cleric.")).toBe(1);
  expect([...host.querySelectorAll("a")].map((link) => link.textContent)).toEqual(expect.arrayContaining(["Result 1", "Result 2"]));
});

it("reads labelled member rows, type badges, headings and counts from the projection", async () => {
  // Spec: IM-DOCUMENTS/F94: labels and asserted members, no wrapper rows or identity-derived headings.
  const claim = ACCEPTED.nodes[0];
  if (claim === undefined) throw new Error("fictional claim missing");
  const literal = (lexical_form: string) => ({ lexical_form, datatype: { value: "http://www.w3.org/2001/XMLSchema#string" }, language: null });
  const fact = (subject: string, predicate: string, text: string) => ({ subject: { value: subject }, predicate: { value: predicate }, object: literal(text) });
  const name = "https://example.invalid/legalName", person = "https://example.invalid/Person", terms = "https://w3id.org/hisqu/dmw/terms#";
  const extra = "Projection-only text.", text = `${DOCUMENT.fullText}\n${extra}`;
  const sources = [{ key: "whole", text, start: 0, end: text.length, parents: [] }, ...EMPTY.sources.map((source, index) => ({ ...source, key: `opaque-${String(index)}`, parents: ["whole"] })), { key: "opaque-extra", text: extra, start: DOCUMENT.fullText.length + 1, end: text.length, parents: ["whole"] }];
  vi.mocked(getRegest).mockResolvedValue({ views: [{ source: "thread#4", view: { ...EMPTY, sources,
    nodes: [{ ...claim, label: "Wrapper", classes: ["urn:Wrapper"], anchors: [{ target: "target", source: "opaque-0", start: 0, end: 16, quote: "Ortwin Fabelmann", status: "placed" }], members: [{ subject: { value: "urn:ortwin" }, predicate: { value: RDF_TYPE }, object: { value: person } }, fact("urn:ortwin", name, "Ortwin Fabelmann"), fact("urn:ortwin", "https://example.invalid/birthplace", "Sonstwo")] }],
    labels: [[name, "name"], [person, "Person"], ["urn:Wrapper", "Wrapper"]],
    triples: [fact("opaque-0", `${terms}segmentType`, "opening"), fact("opaque-1", `${terms}segmentType`, "clause"), fact("opaque-1", `${terms}ordinal`, "7"), fact("opaque-extra", `${terms}segmentType`, "ending"), { subject: { value: claim.key }, predicate: { value: RDF_TYPE }, object: { value: "urn:Wrapper" } }],
  } }] });
  await render();
  const line = host.querySelector("[data-statements]");
  expect([...line?.querySelectorAll("dl > div") ?? []].map((row) => [row.querySelector("dt")?.textContent, row.querySelector("dd")?.textContent])).toEqual([
    ["name", "Ortwin Fabelmann"], ["birthplace", "Sonstwo"],
  ]);
  expect(line?.textContent).toContain("Person");
  expect(line?.querySelector(".app-chip")?.textContent).toBe("Person");
  expect(host.textContent).not.toContain("Not named");
  expect(host.textContent).not.toContain("Wrapper");
  expect(host.textContent).not.toContain("opaque-");
  expect(host.textContent).toContain("Opening");
  expect(host.textContent).toContain("Clause 7");
  expect(host.textContent).toContain("3 texts · 1 statement · 1 accepted");
  expect(occurrences(extra)).toBe(1);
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
