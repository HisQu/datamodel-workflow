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

const DOCUMENT = { documentId: "01a18493-0000-7000-8000-000000000002", version: "d".repeat(40) };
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
