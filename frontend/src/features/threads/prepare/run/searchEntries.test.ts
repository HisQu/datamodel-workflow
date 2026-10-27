import { expect, it, vi } from "vitest";
import { listSourceDocuments } from "../../../../api/content/sourcesApi";
import { searchEntries } from "./searchEntries";
vi.mock("../../../../api/content/sourcesApi", () => ({ listSourceDocuments: vi.fn() }));
it("requests a bounded server search page without fetching document metadata", async () => {
  // Spec: M3-9-C7 entry searches must not fan out across corpus document metadata.
  const corpusVersion = { collectionId: "corpus", commit: "frozen" };
  const signal = new AbortController().signal;
  await searchEntries(corpusVersion, "  Fictional title  ", signal, 60);
  expect(listSourceDocuments).toHaveBeenCalledExactlyOnceWith({ corpusVersion, query: "Fictional title", offset: 60, limit: 30 }, signal);
});
