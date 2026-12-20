// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import i18n from "../../../i18n";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import ThreadSubjectLink from "./ThreadSubjectLink";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));

// Spec: usability round 6b (inspector, 4 Nov): German "Run rows show a cut-off UUID, '01a1a8…' … where the English
// view shows 10701617", captured while the documents' names were still being read. The app's one rule for naming a
// document (DocumentVersionName; F77, F78, F94, F163): until its name is read, or if it cannot be, "Document"
// stands in; the raw reference shows nowhere, not even on hover. Fictional document only.
const DOCUMENT_ID = "0d0c0000-0000-4000-8000-000000000002";
const SUBJECT = `${DOCUMENT_ID}@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2`;

async function rowLabel(language: string): Promise<{ text: string; title: string | null }> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage(language);
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          SourceDocumentContext.Provider,
          { value: READ_THROUGH },
          createElement(ThreadSubjectLink, { subject: SUBJECT, link: false }),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
  const label = container.querySelector("span");
  const found = { text: container.textContent, title: label?.getAttribute("title") ?? null };
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  await i18n.changeLanguage("en");
  return found;
}

it.each([
  ["de", "Dokument", "while its name is read"],
  ["en", "Document", "while its name is read"],
  ["de", "Dokument", "when its name cannot be read"],
] as const)("names a Run's document 'Document' (%s: %s) %s, never by its ID", async (language, standIn, read) => {
  if (read === "while its name is read")
    vi.mocked(readSourceDocument).mockReturnValue(new Promise<never>(() => undefined));
  else vi.mocked(readSourceDocument).mockRejectedValue(new Error("fictional failure"));
  const { text, title } = await rowLabel(language);
  expect(text).toBe(standIn);
  expect(title ?? "").not.toContain(DOCUMENT_ID);
});

it("names a Run's document by its name once it is read, in every language", async () => {
  vi.mocked(readSourceDocument).mockResolvedValue({
    ref: { documentId: DOCUMENT_ID, version: "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2" },
    corpusId: "fictional-corpus",
    key: "V12/0007",
    metadata: {},
    fullText: "Ada Curator",
    unitContexts: new Map(),
    tree: { segmentType: "entry", path: "", start: 0, end: 0, context: null, children: [] },
    segments: [],
  });
  expect((await rowLabel("de")).text).toBe("V12/0007");
  expect((await rowLabel("en")).text).toBe("V12/0007");
});
