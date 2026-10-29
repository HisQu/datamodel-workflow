// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../../../i18n";
import { listDocumentAnnotationSets } from "../../../../api/content/documentAnnotationsApi";
import { listAcceptedStatements, listDocumentResults } from "../../../../api/knowledgeData/knowledgeDataApi";
import { chosenProjectPermits } from "../../../../projects/projectContext";
import { DraftGuardContext } from "../../../processAuthoring/draft/draftGuardContext";
import AddedToDocumentSection from "./AddedToDocumentSection";

vi.mock("../../../../api/content/documentAnnotationsApi", async (original) => ({ ...await original(), listDocumentAnnotationSets: vi.fn() }));
vi.mock("../../../../api/knowledgeData/knowledgeDataApi", async (original) => ({ ...await original(), listDocumentResults: vi.fn(), listAcceptedStatements: vi.fn() }));
vi.mock("../../../threads/live/threadLiveContext", () => ({ useLiveProject: () => null }));
vi.mock("../../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }), chosenProjectPermits: vi.fn() }));
// The span views are the annotation feature's; here they only say which one shows.
vi.mock("../../../annotation/AnnotationSetView", () => ({ default: () => createElement("p", null, "span view") }));
vi.mock("./AnnotationSetEdit", () => ({ default: () => createElement("p", null, "span editor") }));
vi.mock("../../../chatReferences", () => ({ SelectionToChat: ({ children }: { children: unknown }) => children, AskInChatButton: () => null }));

const DOCUMENT = { documentId: "01a18493-0000-7000-8000-000000000002", version: "d".repeat(40) };
let host: HTMLDivElement;
let root: Root;

const requestClose = vi.fn();

async function render() {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(DraftGuardContext.Provider, { value: { register: () => () => undefined, requestClose } },
      createElement(AddedToDocumentSection, { projectId: "project", document: DOCUMENT, segments: [] }))));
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

// Spec: W-15 with Sol S1: a merged set is edited in place, and closing the editor goes through the
// draft guard, which asks before unsaved edits are dropped.
it("edits a merged set in place and closes the editor through the draft guard", async () => {
  vi.mocked(chosenProjectPermits).mockReturnValue(true);
  vi.mocked(listDocumentAnnotationSets).mockResolvedValue([{
    reference: `01a18493-0000-7000-8000-000000000001@${"a".repeat(40)}`, name: "Annotations of a fictional entry", state: "merged", changeSetId: null, origin: [],
    annotationSet: { output_kind: "annotations", document: `${DOCUMENT.documentId}@${DOCUMENT.version}`, label_list: `labels@${"b".repeat(40)}`, annotations: [] },
  }]);
  await render();
  const button = (text: string) => [...host.querySelectorAll("button")].find((each) => each.textContent === text);
  await act(async () => { button("Edit")?.click(); await Promise.resolve(); });
  expect(host.textContent).toContain("span editor");
  await act(async () => { button("Close the editor")?.click(); await Promise.resolve(); });
  expect(requestClose).toHaveBeenCalledTimes(1);
  expect(host.textContent).toContain("span editor");
  await act(async () => { (requestClose.mock.calls[0] as [() => void])[0](); await Promise.resolve(); });
  expect(host.textContent).toContain("span view");
});
