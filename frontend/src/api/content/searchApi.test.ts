import { afterEach, describe, expect, it, vi } from "vitest";
import { ALL_CORPORA, ANY_ATTACHED, searchCorpora, searchLibrary, WHOLE_TEXT } from "./searchApi";

const COMMIT = "c".repeat(40);
const BLOB = "b".repeat(40);
const ENGINE = { engine: "sqlite_fts5", features: [] };

function stubFetch(body: unknown) {
  const fetch = vi.fn((_input: string) => Promise.resolve(Response.json(body)));
  vi.stubGlobal("fetch", fetch);
  return (call = 0) => new URL(String(fetch.mock.calls[call]?.[0]), "https://example.invalid");
}
afterEach(() => { vi.unstubAllGlobals(); });

describe("the corpus search request", () => {
  it("repeats corpus and version, and leaves out what is not asked", async () => {
    const urlOf = stubFetch({ corpus_versions: [], engine: ENGINE, hits: [], total: 0, index: "ready" });
    await searchCorpora("project /", {
      query: '"fictional abbey" OR charter',
      scope: { corpusIds: ["letters", "charters"], versions: [{ collectionId: "rolls", commit: COMMIT }] },
      searchIn: WHOLE_TEXT,
      attached: ANY_ATTACHED,
      scoring: "bm25",
      limit: 20,
    });
    const url = urlOf();
    expect(url.pathname).toContain("/projects/project%20%2F/search");
    expect(url.searchParams.get("query")).toBe('"fictional abbey" OR charter');
    expect(url.searchParams.getAll("corpus")).toEqual(["letters", "charters"]);
    expect(url.searchParams.getAll("version")).toEqual([`rolls@${COMMIT}`]);
    expect(url.searchParams.has("segment_type")).toBe(false);
    expect(url.searchParams.get("limit")).toBe("20");
    for (const name of ["search_in", "attached", "label", "term", "accepted_only", "scoring"]) expect(url.searchParams.has(name)).toBe(false);
  });

  // Spec: Simeon's scoring choice: `constant` is sent; BM25, the server's default, is left out so the
  // field's `/scoring:` may choose; a `/clear` answer says so.
  it("sends constant scoring and reads a cleared answer", async () => {
    const urlOf = stubFetch({ corpus_versions: [], engine: ENGINE, hits: [], cleared: true, total: 0, index: "ready" });
    const result = await searchCorpora("project", { query: "/clear", scope: ALL_CORPORA, searchIn: WHOLE_TEXT, attached: ANY_ATTACHED, scoring: "constant", limit: 5 });
    expect(urlOf().searchParams.get("scoring")).toBe("constant");
    expect(result.cleared).toBe(true);
  });

  // Spec: F141 with Simeon's "Search T-/A-boxes" (CO-12, amended 2 Nov): a search in attached statements
  // says so as the server takes it (`search_in=statements`), and names no kind of segment, which is the text's.
  it("sends a search in attached statements without a kind of segment", async () => {
    const urlOf = stubFetch({ corpus_versions: [], engine: ENGINE, hits: [], total: 0, index: "ready" });
    await searchCorpora("project", { query: "abbess", scope: ALL_CORPORA, searchIn: { kind: "statements" }, attached: ANY_ATTACHED, scoring: "bm25", limit: 5 });
    expect(urlOf().searchParams.get("search_in")).toBe("statements");
    expect(urlOf().searchParams.has("segment_type")).toBe(false);
  });

  // Spec: F88, F91: the search carries the attached-data filters, each named as the server takes it.
  it("sends the attached-data filter, and 'none' alone for nothing attached", async () => {
    const urlOf = stubFetch({ corpus_versions: [], engine: ENGINE, hits: [], total: 0, index: "ready" });
    const annotation = "https://w3id.org/hisqu/dmw/process#Annotation";
    await searchCorpora("project", { query: "charter", scope: ALL_CORPORA, searchIn: WHOLE_TEXT, attached: { kind: "with", kinds: [annotation], labels: ["list-1#person"], terms: ["https://example.invalid/model#Abbot"], acceptedOnly: true }, scoring: "bm25", limit: 5 });
    await searchCorpora("project", { query: "charter", scope: ALL_CORPORA, searchIn: WHOLE_TEXT, attached: { kind: "nothing", acceptedOnly: false }, scoring: "bm25", limit: 5 });
    const named = urlOf(0).searchParams;
    expect([named.getAll("attached"), named.getAll("label"), named.getAll("term"), named.get("accepted_only")]).toEqual([[annotation], ["list-1#person"], ["https://example.invalid/model#Abbot"], "true"]);
    expect(urlOf(1).searchParams.getAll("attached")).toEqual(["none"]);
  });

  it("names no corpus for all of them, and reads hits with their segment", async () => {
    const urlOf = stubFetch({
      corpus_versions: [`letters@${COMMIT}`],
      engine: ENGINE,
      hits: [
        { corpus_version: `letters@${COMMIT}`, document: `doc-1@${BLOB}`, segment: `doc-1@${BLOB}#part.2`, document_key: "Letter 1", short_key: "L/1", snippet: "a [charter]", score: 1.5, attached: [{ kind: "dmwp:ExtractionResult", state: "dmwp:Proposed" }], by_key: true, cited: false },
        { corpus_version: `letters@${COMMIT}`, document: `doc-2@${BLOB}`, segment: null, document_key: "Letter 2", short_key: null, snippet: "", score: 0.5, attached: [], by_key: false, cited: false },
      ],
      total: 41,
      index: "ready",
    });
    const result = await searchCorpora("project", { query: "charter", scope: ALL_CORPORA, searchIn: { kind: "text", segmentType: "part" }, attached: ANY_ATTACHED, scoring: "bm25", limit: 5 });
    const url = urlOf();
    expect(url.searchParams.has("corpus")).toBe(false);
    expect(url.searchParams.has("version")).toBe(false);
    expect(url.searchParams.get("segment_type")).toBe("part");
    expect(result.corpusVersions).toEqual([{ collectionId: "letters", commit: COMMIT }]);
    expect(result.hits.map((hit) => [hit.document.documentId, hit.segmentPath])).toEqual([["doc-1", "part.2"], ["doc-2", null]]);
    expect(result.hits.map((hit) => hit.byKey)).toEqual([true, false]);
    expect(result.cleared).toBe(false);
    // v1's total: how many documents match beyond the page.
    expect(result.total).toBe(41);
    // F136: each hit carries its key's short form as the server writes it, or none.
    expect(result.hits.map((hit) => hit.shortKey)).toEqual(["L/1", null]);
    expect(result.hits.map((hit) => hit.attached)).toEqual([[{ kind: "dmwp:ExtractionResult", state: "dmwp:Proposed" }], []]);
    expect(result.index).toBe("ready");
  });

  // Spec: SG-8, Johannes 16 Nov ("120 Sekunden" is not usable): a search whose index the server is
  // still preparing answers at once and says so, so the screen can say it instead of "Nothing found."
  it("reads that the search index is being prepared", async () => {
    stubFetch({ corpus_versions: [], engine: ENGINE, hits: [], total: 0, index: "preparing" });
    const result = await searchCorpora("project", { query: "charter", scope: ALL_CORPORA, searchIn: WHOLE_TEXT, attached: ANY_ATTACHED, scoring: "bm25", limit: 5 });
    expect(result.index).toBe("preparing");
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
