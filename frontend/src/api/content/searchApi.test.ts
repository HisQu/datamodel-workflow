import { afterEach, describe, expect, it, vi } from "vitest";
import { ALL_CORPORA, searchCorpora, searchLibrary } from "./searchApi";

const COMMIT = "c".repeat(40);
const BLOB = "b".repeat(40);
const ENGINE = { engine: "sqlite_fts5", features: [] };

function stubFetch(body: unknown) {
  const fetch = vi.fn().mockResolvedValue(Response.json(body));
  vi.stubGlobal("fetch", fetch);
  return (call = 0) => new URL(String(fetch.mock.calls[call]?.[0]), "https://example.invalid");
}
afterEach(() => { vi.unstubAllGlobals(); });

describe("the corpus search request", () => {
  it("repeats corpus and version, and leaves out what is not asked", async () => {
    const urlOf = stubFetch({ corpus_versions: [], engine: ENGINE, hits: [] });
    await searchCorpora("project /", {
      query: '"fictional abbey" OR charter',
      scope: { corpusIds: ["letters", "charters"], versions: [{ collectionId: "rolls", commit: COMMIT }] },
      segmentType: null,
      limit: 20,
    });
    const url = urlOf();
    expect(url.pathname).toContain("/projects/project%20%2F/search");
    expect(url.searchParams.get("query")).toBe('"fictional abbey" OR charter');
    expect(url.searchParams.getAll("corpus")).toEqual(["letters", "charters"]);
    expect(url.searchParams.getAll("version")).toEqual([`rolls@${COMMIT}`]);
    expect(url.searchParams.has("segment_type")).toBe(false);
    expect(url.searchParams.get("limit")).toBe("20");
  });

  it("names no corpus for all of them, and reads hits with their segment", async () => {
    const urlOf = stubFetch({
      corpus_versions: [`letters@${COMMIT}`],
      engine: ENGINE,
      hits: [
        { corpus_version: `letters@${COMMIT}`, document: `doc-1@${BLOB}`, segment: `doc-1@${BLOB}#part.2`, document_key: "Letter 1", snippet: "a [charter]", score: 1.5 },
        { corpus_version: `letters@${COMMIT}`, document: `doc-2@${BLOB}`, segment: null, document_key: "Letter 2", snippet: "", score: 0.5 },
      ],
    });
    const result = await searchCorpora("project", { query: "charter", scope: ALL_CORPORA, segmentType: "part", limit: 5 });
    const url = urlOf();
    expect(url.searchParams.has("corpus")).toBe(false);
    expect(url.searchParams.has("version")).toBe(false);
    expect(url.searchParams.get("segment_type")).toBe("part");
    expect(result.corpusVersions).toEqual([{ collectionId: "letters", commit: COMMIT }]);
    expect(result.hits.map((hit) => [hit.document.documentId, hit.segmentPath])).toEqual([["doc-1", "part.2"], ["doc-2", null]]);
  });
});

describe("the library search request", () => {
  it("sends kinds and content types, and a blank query to list by type", async () => {
    const urlOf = stubFetch({ content_version: COMMIT, items: [{ kind: "artifact", reference: `notes@${BLOB}`, name: "Notes", description: "", schema: "markdown", snippet: null, score: 0 }] });
    const items = await searchLibrary("project", { query: "", kinds: ["artifact"], contentTypes: ["markdown", "glossary"], limit: 100 });
    const url = urlOf();
    expect(url.pathname).toContain("/projects/project/content/library/search");
    expect(url.searchParams.get("query")).toBe("");
    expect(url.searchParams.getAll("kinds")).toEqual(["artifact"]);
    expect(url.searchParams.getAll("schemas")).toEqual(["markdown", "glossary"]);
    expect(items).toEqual([{ kind: "artifact", reference: `notes@${BLOB}`, name: "Notes", contentType: "markdown", snippet: null }]);
  });
});
