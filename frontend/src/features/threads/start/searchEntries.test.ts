import { beforeEach, expect, it, vi } from "vitest";
import { listSourceDocuments, readSourceDocument } from "../../../api/content/sourcesApi";
import { searchEntries } from "./searchEntries";
vi.mock("../../../api/content/sourcesApi", () => ({ listSourceDocuments: vi.fn(), readSourceDocument: vi.fn() }));
const corpusVersion = { collectionId: "corpus", commit: "frozen" };
const document = (key: string) => ({ key, ref: { documentId: key, version: "blob" } });
beforeEach(() => { vi.resetAllMocks(); });
it("searches keys and titles across pages of the exact corpus version", async () => {
  vi.mocked(listSourceDocuments).mockResolvedValueOnce({ corpusVersion, totalDocumentCount: 3, documents: [document("alpha"), document("beta")] }).mockResolvedValueOnce({ corpusVersion, totalDocumentCount: 3, documents: [document("gamma")] });
  vi.mocked(readSourceDocument).mockImplementation((reference) => Promise.resolve({ ref: reference, key: reference.documentId, metadata: { title: reference.documentId === "gamma" ? "Alpha history" : "Other" }, fullText: "Fictional", segments: [] }));
  const result = await searchEntries(corpusVersion, "ALPHA", new AbortController().signal);
  expect(result.map((entry) => entry.ref.documentId)).toEqual(["alpha", "gamma"]);
  expect(listSourceDocuments).toHaveBeenLastCalledWith({ corpusVersion, offset: 2, limit: 100 }, expect.any(AbortSignal));
  expect(readSourceDocument).not.toHaveBeenCalledWith(document("alpha").ref, expect.anything());
});
it("lists initial choices without reading every document", async () => {
  vi.mocked(listSourceDocuments).mockResolvedValue({ corpusVersion, totalDocumentCount: 1, documents: [document("alpha")] });
  expect(await searchEntries(corpusVersion, "", new AbortController().signal)).toEqual([document("alpha")]);
  expect(readSourceDocument).not.toHaveBeenCalled();
});
