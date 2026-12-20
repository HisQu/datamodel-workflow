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
afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the corpus search request", () => {
  it("repeats corpus and version, and leaves out what is not asked", async () => {
    const urlOf = stubFetch({
      corpus_versions: [],
      engine: ENGINE,
      hits: [],
      total: 0,
      next_offset: null,
      index: "ready",
    });
    await searchCorpora("project /", {
      query: '"fictional abbey" OR charter',
      scope: { corpusIds: ["letters", "charters"], versions: [{ collectionId: "rolls", commit: COMMIT }] },
      searchIn: WHOLE_TEXT,
      attached: ANY_ATTACHED,
      scoring: "bm25",
      unit: null,
      offset: 0,
      limit: 20,
    });
    const url = urlOf();
    expect(url.pathname).toContain("/projects/project%20%2F/search");
    expect(url.searchParams.get("query")).toBe('"fictional abbey" OR charter');
    expect(url.searchParams.getAll("corpus")).toEqual(["letters", "charters"]);
    expect(url.searchParams.getAll("version")).toEqual([`rolls@${COMMIT}`]);
    expect(url.searchParams.has("segment_type")).toBe(false);
    expect(url.searchParams.get("limit")).toBe("20");
    for (const name of ["search_in", "attached", "label", "term", "accepted_only", "scoring", "unit", "offset"])
      expect(url.searchParams.has(name)).toBe(false);
    // Spec: Simeon's scoring choice: `constant` is sent; BM25, the server's default, is left out so the
    // field's `/scoring:` may choose; a `/clear` answer says so.
    // sends constant scoring and reads a cleared answer.
    {
      const urlOf = stubFetch({
        corpus_versions: [],
        engine: ENGINE,
        hits: [],
        cleared: true,
        total: 0,
        next_offset: null,
        index: "ready",
      });
      const result = await searchCorpora("project", {
        query: "/clear",
        scope: ALL_CORPORA,
        searchIn: WHOLE_TEXT,
        attached: ANY_ATTACHED,
        scoring: "constant",
        unit: null,
        offset: 0,
        limit: 5,
      });
      expect(urlOf().searchParams.get("scoring")).toBe("constant");
      expect(result.cleared).toBe(true);
    }
    // Spec: F141 with Simeon's "Search T-/A-boxes" (CO-12, amended 2 Nov): a search in attached statements
    // says so as the server takes it (`search_in=statements`), and names no kind of segment, which is the text's.
    // sends a search in attached statements without a kind of segment.
    {
      const urlOf = stubFetch({
        corpus_versions: [],
        engine: ENGINE,
        hits: [],
        total: 0,
        next_offset: null,
        index: "ready",
      });
      await searchCorpora("project", {
        query: "abbess",
        scope: ALL_CORPORA,
        searchIn: { kind: "statements" },
        attached: ANY_ATTACHED,
        scoring: "bm25",
        unit: null,
        offset: 0,
        limit: 5,
      });
      expect(urlOf().searchParams.get("search_in")).toBe("statements");
      expect(urlOf().searchParams.has("segment_type")).toBe(false);
    }
    // names no corpus for all of them, and reads hits with their segment.
    {
      const urlOf = stubFetch({
        corpus_versions: [`letters@${COMMIT}`],
        engine: ENGINE,
        hits: [
          {
            corpus_version: `letters@${COMMIT}`,
            document: `doc-1@${BLOB}`,
            segment: `doc-1@${BLOB}#part.2`,
            document_key: "Letter 1",
            short_key: "L/1",
            unit: null,
            snippet: { text: "a charter", matches: [[2, 9]] },
            context: null,
            context_segment: null,
            score: 1.5,
            attached: [{ kind: "dmwp:ExtractedStatements", state: "dmwp:Proposed" }],
            by_key: true,
          },
          {
            corpus_version: `letters@${COMMIT}`,
            document: `doc-2@${BLOB}`,
            segment: null,
            document_key: "Letter 2",
            short_key: null,
            unit: null,
            snippet: { text: "", matches: [] },
            context: null,
            context_segment: null,
            score: 0.5,
            attached: [],
            by_key: false,
          },
        ],
        total: 41,
        next_offset: 2,
        index: "ready",
      });
      const result = await searchCorpora("project", {
        query: "charter",
        scope: ALL_CORPORA,
        searchIn: { kind: "text", segmentType: "part" },
        attached: ANY_ATTACHED,
        scoring: "bm25",
        unit: null,
        offset: 0,
        limit: 5,
      });
      const url = urlOf();
      expect(url.searchParams.has("corpus")).toBe(false);
      expect(url.searchParams.has("version")).toBe(false);
      expect(url.searchParams.get("segment_type")).toBe("part");
      expect(result.corpusVersions).toEqual([{ collectionId: "letters", commit: COMMIT }]);
      expect(result.hits.map((hit) => [hit.document.documentId, hit.segmentPath])).toEqual([
        ["doc-1", "part.2"],
        ["doc-2", null],
      ]);
      expect(result.hits.map((hit) => hit.byKey)).toEqual([true, false]);
      expect(result.cleared).toBe(false);
      // v1's total: how many documents match beyond the page.
      expect(result.total).toBe(41);
      // Where the next page starts, as the server says (Sol r1 F5).
      expect(result.nextOffset).toBe(2);
      // F136: each hit carries its key's short form as the server writes it, or none.
      expect(result.hits.map((hit) => hit.shortKey)).toEqual(["L/1", null]);
      expect(result.hits.map((hit) => hit.attached)).toEqual([
        [{ kind: "dmwp:ExtractedStatements", state: "dmwp:Proposed" }],
        [],
      ]);
      expect(result.index).toBe("ready");
    }
  });

  // Spec: F88, F91: the search carries the attached-data filters, each named as the server takes it.
  it("sends the attached-data filter, and 'none' alone for nothing attached", async () => {
    const urlOf = stubFetch({
      corpus_versions: [],
      engine: ENGINE,
      hits: [],
      total: 0,
      next_offset: null,
      index: "ready",
    });
    const annotation = "https://w3id.org/hisqu/dmw/process#Annotation";
    await searchCorpora("project", {
      query: "charter",
      scope: ALL_CORPORA,
      searchIn: WHOLE_TEXT,
      attached: {
        kind: "with",
        kinds: [annotation],
        labels: ["list-1#person"],
        terms: ["https://example.invalid/model#Abbot"],
        acceptedOnly: true,
      },
      scoring: "bm25",
      unit: null,
      offset: 0,
      limit: 5,
    });
    await searchCorpora("project", {
      query: "charter",
      scope: ALL_CORPORA,
      searchIn: WHOLE_TEXT,
      attached: { kind: "nothing", acceptedOnly: false },
      scoring: "bm25",
      unit: null,
      offset: 0,
      limit: 5,
    });
    const named = urlOf(0).searchParams;
    expect([named.getAll("attached"), named.getAll("label"), named.getAll("term"), named.get("accepted_only")]).toEqual(
      [[annotation], ["list-1#person"], ["https://example.invalid/model#Abbot"], "true"],
    );
    expect(urlOf(1).searchParams.getAll("attached")).toEqual(["none"]);
  });

  // Spec: SG-8, Johannes 16 Nov ("120 Sekunden" is not usable): a search whose index the server is
  // still preparing answers at once and says so, so the screen can say it instead of "Nothing found."
  it("reads that the search index is being prepared", async () => {
    stubFetch({ corpus_versions: [], engine: ENGINE, hits: [], total: 0, next_offset: null, index: "preparing" });
    const result = await searchCorpora("project", {
      query: "charter",
      scope: ALL_CORPORA,
      searchIn: WHOLE_TEXT,
      attached: ANY_ATTACHED,
      scoring: "bm25",
      unit: null,
      offset: 0,
      limit: 5,
    });
    expect(result.index).toBe("preparing");
  });

  // Spec: #218: a hit can be one unit, such as a regest with its head; the request names the unit and
  // the page, and a hit reads its own segment, its context's and where its matches lie, brackets of the
  // text's own staying text.
  it("asks for a page of unit hits and reads a unit, its context and its spans", async () => {
    const urlOf = stubFetch({
      corpus_versions: [`letters@${COMMIT}`],
      engine: ENGINE,
      hits: [
        {
          corpus_version: `letters@${COMMIT}`,
          document: `doc-1@${BLOB}`,
          segment: `doc-1@${BLOB}#subentry.2`,
          unit: `doc-1@${BLOB}#subentry.2`,
          document_key: "Letter 1",
          short_key: null,
          snippet: { text: "Seal [sic] granted", matches: [[11, 18]] },
          context: { text: "Hugo Klammer", matches: [] },
          context_segment: `doc-1@${BLOB}#head`,
          score: 1,
          attached: [],
          by_key: false,
        },
      ],
      total: 21,
      next_offset: null,
      index: "ready",
    });
    const result = await searchCorpora("project", {
      query: "granted",
      scope: ALL_CORPORA,
      searchIn: WHOLE_TEXT,
      attached: ANY_ATTACHED,
      scoring: "bm25",
      unit: "subentry",
      offset: 20,
      limit: 20,
    });
    expect([urlOf().searchParams.get("unit"), urlOf().searchParams.get("offset")]).toEqual(["subentry", "20"]);
    const [hit] = result.hits;
    expect([hit?.unitPath, hit?.contextPath, hit?.context?.text]).toEqual(["subentry.2", "head", "Hugo Klammer"]);
    expect(hit?.snippet).toEqual({ text: "Seal [sic] granted", matches: [[11, 18]] });
  });

  // Spec: Sol r1 F7: the server counts spans in Unicode code points; a character beyond the BMP before
  // a match still marks the match, not a letter beside it.
  it("marks a match after a character beyond the BMP", async () => {
    stubFetch({
      corpus_versions: [],
      engine: ENGINE,
      hits: [
        {
          corpus_version: `letters@${COMMIT}`,
          document: `doc-1@${BLOB}`,
          segment: null,
          unit: null,
          document_key: "L",
          short_key: null,
          snippet: { text: "\u{1F4DC} charter", matches: [[2, 9]] },
          context: null,
          context_segment: null,
          score: 1,
          attached: [],
          by_key: false,
        },
      ],
      total: 1,
      next_offset: null,
      index: "ready",
    });
    const result = await searchCorpora("project", {
      query: "charter",
      scope: ALL_CORPORA,
      searchIn: WHOLE_TEXT,
      attached: ANY_ATTACHED,
      scoring: "bm25",
      unit: null,
      offset: 0,
      limit: 5,
    });
    const snippet = result.hits[0]?.snippet;
    expect(snippet?.matches.map(([start, end]) => snippet.text.slice(start, end))).toEqual(["charter"]);
  });

  it("refuses a match span outside its snippet", async () => {
    stubFetch({
      corpus_versions: [],
      engine: ENGINE,
      hits: [
        {
          corpus_version: `letters@${COMMIT}`,
          document: `doc-1@${BLOB}`,
          segment: null,
          unit: null,
          document_key: "L",
          short_key: null,
          snippet: { text: "ab", matches: [[1, 5]] },
          context: null,
          context_segment: null,
          score: 1,
          attached: [],
          by_key: false,
        },
      ],
      total: 1,
      next_offset: null,
      index: "ready",
    });
    await expect(
      searchCorpora("project", {
        query: "a",
        scope: ALL_CORPORA,
        searchIn: WHOLE_TEXT,
        attached: ANY_ATTACHED,
        scoring: "bm25",
        unit: null,
        offset: 0,
        limit: 5,
      }),
    ).rejects.toThrow();
  });
});

describe("the library search request", () => {
  it("sends kinds and content types, and a blank query to list by type", async () => {
    const urlOf = stubFetch({
      content_version: COMMIT,
      items: [
        {
          kind: "artifact",
          reference: `notes@${BLOB}`,
          name: "Notes",
          description: "",
          schema: "markdown",
          snippet: null,
          score: 0,
        },
      ],
    });
    const items = await searchLibrary("project", {
      query: "",
      kinds: ["artifact"],
      contentTypes: ["markdown", "glossary"],
      limit: 100,
    });
    const url = urlOf();
    expect(url.pathname).toContain("/projects/project/content/library/search");
    expect(url.searchParams.get("query")).toBe("");
    expect(url.searchParams.getAll("kinds")).toEqual(["artifact"]);
    expect(url.searchParams.getAll("schemas")).toEqual(["markdown", "glossary"]);
    expect(items).toEqual([
      { kind: "artifact", reference: `notes@${BLOB}`, name: "Notes", contentType: "markdown", snippet: null },
    ]);
  });
});
