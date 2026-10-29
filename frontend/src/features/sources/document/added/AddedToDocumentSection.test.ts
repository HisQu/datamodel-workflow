// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../../../i18n";
import { listDocumentAnnotationSets } from "../../../../api/content/documentAnnotationsApi";
import { listAcceptedStatements, listDocumentResults } from "../../../../api/knowledgeData/knowledgeDataApi";
import { chosenProjectPermits } from "../../../../projects/projectContext";
import AddedToDocumentSection from "./AddedToDocumentSection";

vi.mock("../../../../api/content/documentAnnotationsApi", async (original) => ({ ...await original(), listDocumentAnnotationSets: vi.fn() }));
vi.mock("../../../../api/knowledgeData/knowledgeDataApi", async (original) => ({ ...await original(), listDocumentResults: vi.fn(), listAcceptedStatements: vi.fn() }));
vi.mock("../../../threads/live/threadLiveContext", () => ({ useLiveProject: () => null }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }), chosenProjectPermits: vi.fn() }));
// The span views are the annotation feature's; here they only say which one shows.
vi.mock("../../../annotation/AnnotationSetView", () => ({ default: () => createElement("p", null, "span view") }));
vi.mock("./AnnotationSetEdit", () => ({ default: ({ reference, onClose }: { reference: string; onClose: () => void }) => createElement("button", { type: "button", onClick: onClose }, `span editor on ${reference}`) }));
// What the project's live Threads say about the document: a change makes the section read again.
let activity = "first";
vi.mock("./documentActivity", () => ({ documentActivity: () => activity }));
vi.mock("../../../chatReferences", () => ({ SelectionToChat: ({ children }: { children: unknown }) => children, AskInChatButton: ({ subject }: { subject: { reference: string } }) => createElement("span", null, `asks about ${subject.reference}`) }));

const DOCUMENT = { documentId: "01a18493-0000-7000-8000-000000000002", version: "d".repeat(40) };
const SET_ITEM = "01a18493-0000-7000-8000-000000000001";
/** A merged content set at the blob `blob` repeated. */
const merged = (blob: string) => ({
  reference: `${SET_ITEM}@${blob.repeat(40)}`, name: "Annotations of a fictional entry", state: "merged" as const, changeSetId: null, origin: [],
  annotationSet: { output_kind: "annotations" as const, document: `${DOCUMENT.documentId}@${DOCUMENT.version}`, label_list: `labels@${"b".repeat(40)}`, annotations: [] },
});
let host: HTMLDivElement;
let root: Root;

async function render() {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(AddedToDocumentSection, { projectId: "project", document: DOCUMENT, segments: [] })));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
}

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([]);
  vi.mocked(listDocumentResults).mockResolvedValue([]);
  vi.mocked(listAcceptedStatements).mockResolvedValue([]);
  activity = "first";
});
afterEach(() => { act(() => { root.unmount(); }); host.remove(); });

// Spec: P-B / DR-C-11 (start-ux's Sol r3, E15): a reader of a document nothing was added to sees no
// empty "Added to this document" section; someone who may propose still sees it, empty.
it("hides an empty section from a reader who may not propose", async () => {
  vi.mocked(chosenProjectPermits).mockReturnValue(false);
  await render();
  expect(host.textContent).not.toContain("Added to this document");

  vi.mocked(chosenProjectPermits).mockReturnValue(true);
  await render();
  expect(host.textContent).toContain("Added to this document");
});

// Spec: W-15: a merged set is edited in place; the editor's own close (which asks the draft guard
// first, AnnotationSetEdit.test.ts) shows the set again.
it("edits a merged set in place and shows it again once the editor closes", async () => {
  vi.mocked(chosenProjectPermits).mockReturnValue(true);
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([merged("a")]);
  await render();
  const button = (text: string) => [...host.querySelectorAll("button")].find((each) => each.textContent === text);
  await act(async () => { button("Edit")?.click(); await Promise.resolve(); });
  expect(host.textContent).toContain(`span editor on ${SET_ITEM}@${"a".repeat(40)}`);
  expect(button("Edit")).toBeUndefined();
  await act(async () => { button(`span editor on ${SET_ITEM}@${"a".repeat(40)}`)?.click(); await Promise.resolve(); });
  expect(host.textContent).toContain("span view");
});

// Spec: Sol S4: a refresh that brings a newer version of the set keeps the open editor, on the
// version its unsaved edits are based on; the save then meets the newer one in its review.
it("keeps an open editor, and its version, when a refresh brings a newer version", async () => {
  vi.mocked(chosenProjectPermits).mockReturnValue(true);
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([merged("a")]);
  await render();
  const button = (text: string) => [...host.querySelectorAll("button")].find((each) => each.textContent === text);
  await act(async () => { button("Edit")?.click(); await Promise.resolve(); });

  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([merged("c")]);
  activity = "a Thread about the document moved";
  await render();
  expect(listDocumentAnnotationSets).toHaveBeenCalledTimes(2);
  expect(host.textContent).toContain(`span editor on ${SET_ITEM}@${"a".repeat(40)}`);
  // Spec: Sol S6: chat asks about the version on screen, not the newer one.
  expect(host.textContent).toContain(`asks about ${SET_ITEM}@${"a".repeat(40)}`);
});
