// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import i18n from "../../../i18n";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import KnowledgeDataSection from "./KnowledgeDataSection";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => ({ open: vi.fn() }) }));
// The viewer is signed in; the project's member list is empty.
vi.mock("../../../session/sessionContext", async (original) => ({ ...await original(), useSession: () => ({ session: { status: "signedIn", session: { account: { userId: "viewer" } } } }) }));
vi.mock("../../../api/access/accessApi", async (original) => ({ ...await original(), listProjectPeople: () => Promise.resolve([]) }));

// A fictional result about a fictional register entry; nothing real.
const DOCUMENT = "0d0c0000-0000-4000-8000-000000000001@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2";
const RESULT = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b#7";

it("names each result's document as the app names a document, and keeps its reference out of sight", async () => {
  // Spec: F154 oversight (orchestrator, 3 Nov 16:46, item 2): the knowledge data inbox showed a raw document
  // reference; it shows the document's name (its title, else its key), linking to the result as before.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(readSourceDocument).mockResolvedValue({
    ref: { documentId: "0d0c0000-0000-4000-8000-000000000001", version: "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2" },
    corpusId: "fictional-corpus", key: "V12/0003", metadata: {}, fullText: "Ada Curator", segments: [],
  });
  const entry = { source: RESULT, iri: "https://example.invalid/result", document: DOCUMENT, statements: 3, by: "viewer", recordedAt: "2026-11-03T09:00:00Z", newerPendingCount: 0 };
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(SourceDocumentContext.Provider, { value: READ_THROUGH }, createElement(KnowledgeDataSection, { projectId: "fictional-project", entries: [entry] }))));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const link = container.querySelector("li a");
    expect(link?.textContent).toBe("V12/0003");
    expect(link?.getAttribute("href")).toContain("0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b");
    expect(container.textContent).not.toContain("0d0c0000");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
  }
});
