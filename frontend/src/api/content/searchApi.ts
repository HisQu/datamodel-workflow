import {
  formatCollectionVersionRef,
  parseCollectionVersionRef,
  parseContentAddress,
  type CollectionVersionRef,
  type DocumentVersionRef,
} from "../../shared/references/contentReferences";
import type { ApiSchema } from "../apiSchema";
import { requestJson, withQuery } from "../http/httpClient";
import {
  JsonContractError,
  readArray,
  readBoolean,
  readInteger,
  readIntegerRecord,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import { readCollectionVersionRef, readDocumentVersionRef, readStringList } from "./contentDecoders";
import { ITEM_KINDS, type ItemKind } from "./reviewDecoders";

/**
 * DMW's one search (`docs/components/content.md` D-16, "As built: one search"): the project's
 * corpora in one query, and the library's items in the same syntax (F20, F31, F38). A snippet
 * names its matches as character spans, so a text's own brackets stay text (#218).
 */

/** An excerpt shown for a hit, and where the query matches in it. */
export interface SearchSnippet {
  readonly text: string;
  /** `[start, end)` offsets into `text` as JavaScript counts them (UTF-16 units), in order, never overlapping. */
  readonly matches: readonly (readonly [number, number])[];
}

/** The engine this installation runs and what queries may use beyond words, phrases, AND, OR. */
export interface SearchEngine {
  readonly engine: ApiSchema<"SearchEngineBody">["engine"];
  readonly features: readonly string[];
}

/** The engine feature for `word~1` and `word~2`. */
export const FUZZY_FEATURE = "fuzzy";

/** Which corpora a search covers. Empty lists search all of the project's corpora. */
export interface CorpusSearchScope {
  /** Corpus IDs, each searched at its latest version. */
  readonly corpusIds: readonly string[];
  /** Exact corpus versions. */
  readonly versions: readonly CollectionVersionRef[];
}

export const ALL_CORPORA: CorpusSearchScope = { corpusIds: [], versions: [] };

/**
 * Which documents a search or a document list keeps by the data attached to them (F88, F91;
 * Simeon's regest search): every kind, label and model term named, or nothing attached (v1's
 * raw regests). Kinds are classes of the DMW process ontology, labels `<label list item ID>#<key>`,
 * terms IRIs of the project's model.
 */
export type AttachedFilter =
  | {
      readonly kind: "with";
      readonly kinds: readonly string[];
      readonly labels: readonly string[];
      readonly terms: readonly string[];
      readonly acceptedOnly: boolean;
    }
  | { readonly kind: "nothing"; readonly acceptedOnly: boolean };

/** A filter that names what the documents must have attached. */
export type AttachedWithFilter = Extract<AttachedFilter, { readonly kind: "with" }>;

/** Keeps every document. */
export const ANY_ATTACHED: AttachedWithFilter = { kind: "with", kinds: [], labels: [], terms: [], acceptedOnly: false };

/** The filter as the search and the document lists take it in their query. */
export function attachedFilterQuery(
  filter: AttachedFilter,
): Readonly<Record<string, readonly string[] | string | null>> {
  const acceptedOnly = filter.acceptedOnly ? "true" : null;
  if (filter.kind === "nothing") {
    return { attached: [NOTHING_ATTACHED], label: [], term: [], accepted_only: acceptedOnly };
  }
  return { attached: filter.kinds, label: filter.labels, term: filter.terms, accepted_only: acceptedOnly };
}

/** The server's `attached=none` (`attached_bodies.py`). */
const NOTHING_ATTACHED = "none";

/** One kind of data attached to a document, in its state; both are DMW process ontology terms. */
export interface AttachedForm {
  readonly kind: string;
  /** `dmwp:Accepted` or `dmwp:Proposed`. */
  readonly state: string;
}

/** What the filters can name in a project, each with how many documents have it. */
export interface AttachedChoices {
  /** Documents with each data class attached, the most developed class first. */
  readonly kinds: readonly { readonly kind: string; readonly documents: number }[];
  readonly labels: readonly AttachedLabelChoice[];
  /** Documents whose attached statements say a text, for a search in them (F141). */
  readonly statedDocuments: number;
  readonly terms: readonly { readonly term: string; readonly documents: number }[];
  /** The model version to name the terms by (PC-5): the project's latest; `null` without project content. */
  readonly termsNamedAt: CollectionVersionRef | null;
}

export interface AttachedLabelChoice {
  /** As the filter names it: `<label list item ID>#<key>`. */
  readonly label: string;
  /** A version of its label list, to read the label's name from. */
  readonly labelList: string;
  readonly key: string;
  readonly documents: number;
  /** Documents with it per kind of segment it lies in, for a search limited to one (F141). */
  readonly segments: Readonly<Record<string, number>>;
}

/** A document's attached data, the most developed form first; empty for a raw document. */
export function readAttachedForms(owner: JsonObject): readonly AttachedForm[] {
  return readArray(owner["attached"], "attached data", (value) => {
    const form = readObject(value, "attached form");
    return { kind: readString(form, "kind"), state: readString(form, "state") };
  });
}

export function readAttachedChoices(projectId: string, signal?: AbortSignal): Promise<AttachedChoices> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/attached-data`,
    signal,
    decodeResponse: (body) => {
      const choices = readObject(body, "attached-data choices");
      return {
        kinds: readArray(choices["kinds"], "kinds", (value) => {
          const kind = readObject(value, "kind");
          return { kind: readString(kind, "kind"), documents: readInteger(kind, "documents") };
        }),
        labels: readArray(choices["labels"], "labels", (value) => {
          const label = readObject(value, "label");
          return {
            label: readString(label, "label"),
            labelList: readString(label, "label_list"),
            key: readString(label, "key"),
            documents: readInteger(label, "documents"),
            segments: readIntegerRecord(label, "segments"),
          };
        }),
        statedDocuments: readInteger(choices, "stated_documents"),
        terms: readArray(choices["terms"], "terms", (value) => {
          const term = readObject(value, "term");
          return { term: readString(term, "term"), documents: readInteger(term, "documents") };
        }),
        termsNamedAt: readNullableCorpusVersion(readNullableString(choices, "terms_named_at")),
      };
    },
  });
}

/**
 * Where a search matches its words (F141): the documents' text, in one kind of segment or the
 * whole document, or what the statements attached to them say (`search_in=statements`).
 */
export type SearchIn =
  | { readonly kind: "text"; /** `null`: the whole document. */ readonly segmentType: string | null }
  | { readonly kind: "statements" };

export const WHOLE_TEXT: SearchIn = { kind: "text", segmentType: null };

/** How matching text is scored (R-1): BM25, or Simeon's `constant`, each matching word alike. */
export type SearchScoring = "bm25" | "constant";

export interface CorpusSearchRequest {
  readonly query: string;
  readonly scope: CorpusSearchScope;
  readonly searchIn: SearchIn;
  readonly attached: AttachedFilter;
  readonly scoring: SearchScoring;
  /** A kind of segment that repeats (a corpus's `unitTypes`): each hit is one such segment, with the segment that leads it as context (#218); `null` for whole documents. */
  readonly unit: string | null;
  /** How many hits come before the page. */
  readonly offset: number;
  readonly limit: number;
}

/** One document found, or one unit of it (#218), with the segment where it matches most, if the engine names one. */
export interface CorpusSearchHit {
  readonly corpusVersion: CollectionVersionRef;
  readonly document: DocumentVersionRef;
  readonly segmentPath: string | null;
  readonly documentKey: string;
  /** The key as its corpus's key forms write it short, such as `3/57` (F136); `null` if none does. */
  readonly shortKey: string | null;
  /**
   * The hit's own segment where a hit is one: what it opens and a Run started from it works on
   * (#104), a unit searched for (#218) or the part a citation names (`3/58/1`, F140); `null` for a
   * whole document.
   */
  readonly unitPath: string | null;
  readonly snippet: SearchSnippet;
  /** A unit hit's context, the segment that leads it, around its match. */
  readonly context: SearchSnippet | null;
  /** The segment `context` is from, which a Run started on the unit reads with it (#104). */
  readonly contextPath: string | null;
  readonly attached: readonly AttachedForm[];
  /** The query is this document's key, in full or in a short form its corpus declares; such hits come first. */
  readonly byKey: boolean;
}

export interface CorpusSearchResult {
  readonly corpusVersions: readonly CollectionVersionRef[];
  readonly engine: SearchEngine;
  readonly hits: readonly CorpusSearchHit[];
  /** The query was the field's `/clear`: the search's settings are cleared; nothing was searched. */
  readonly cleared: boolean;
  /** How many hits match in all, beyond this page (v1's total). */
  readonly total: number;
  /** Where the next page starts; `null` when no more can be listed. */
  readonly nextOffset: number | null;
  /** `preparing`: a corpus version's search index is still being prepared, so the words were not searched; key matches are listed. */
  readonly index: SearchIndexState;
}

/** Whether the server could search the words: its index for every corpus version is ready, or one is being prepared. */
export const SEARCH_INDEX_STATES = ["ready", "preparing"] as const;
export type SearchIndexState = (typeof SEARCH_INDEX_STATES)[number];

export interface LibrarySearchRequest {
  /** Blank lists the items of the kinds and content types named, by name. */
  readonly query: string;
  readonly kinds: readonly ItemKind[];
  /** Artifact content types; empty for every type. */
  readonly contentTypes: readonly string[];
  readonly limit: number;
}

/** A library item at the project's latest `main`. */
export interface LibrarySearchItem {
  readonly kind: ItemKind;
  readonly reference: string;
  readonly name: string;
  /** An artifact's content type, such as `markdown`; `null` for other kinds. */
  readonly contentType: string | null;
  /** The body around its first match; `null` for a blank query or a match in the name only. */
  readonly snippet: SearchSnippet | null;
}

/** The library search answers with at most this many items. */
export const LIBRARY_SEARCH_LIMIT = 100;

export function readSearchEngine(signal?: AbortSignal): Promise<SearchEngine> {
  return requestJson({
    method: "GET",
    path: "/content/search-engine",
    signal,
    decodeResponse: (body) => decodeEngine(readObject(body, "search engine")),
  });
}

export function searchCorpora(
  projectId: string,
  request: CorpusSearchRequest,
  signal?: AbortSignal,
): Promise<CorpusSearchResult> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/search`, {
      query: request.query,
      corpus: request.scope.corpusIds,
      version: request.scope.versions.map(formatCollectionVersionRef),
      segment_type: request.searchIn.kind === "text" ? request.searchIn.segmentType : null,
      search_in: request.searchIn.kind === "text" ? null : request.searchIn.kind,
      // BM25 is the server's default; left out, the field's `/scoring:` may choose.
      scoring: request.scoring === "bm25" ? null : request.scoring,
      unit: request.unit,
      offset: request.offset === 0 ? null : request.offset,
      limit: request.limit,
      ...attachedFilterQuery(request.attached),
    }),
    signal,
    decodeResponse: (body) => {
      const result = readObject(body, "search result");
      return {
        corpusVersions: readStringList(result, "corpus_versions").map(decodeCorpusVersion),
        engine: decodeEngine(readObject(result["engine"], "search engine")),
        hits: readArray(result["hits"], "search hits", (value) => decodeHit(readObject(value, "search hit"))),
        cleared: result["cleared"] === true,
        total: readInteger(result, "total"),
        nextOffset: readNullableInteger(result, "next_offset"),
        index: readOneOf(result, "index", SEARCH_INDEX_STATES),
      };
    },
  });
}

export function searchLibrary(
  projectId: string,
  request: LibrarySearchRequest,
  signal?: AbortSignal,
): Promise<readonly LibrarySearchItem[]> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/library/search`, {
      query: request.query,
      kinds: request.kinds,
      schemas: request.contentTypes,
      limit: request.limit,
    }),
    signal,
    decodeResponse: (body) =>
      readArray(readObject(body, "library search")["items"], "library items", (value) => {
        const item = readObject(value, "library item");
        return {
          kind: readOneOf(item, "kind", ITEM_KINDS),
          reference: readString(item, "reference"),
          name: readString(item, "name"),
          contentType: readNullableString(item, "schema"),
          snippet: item["snippet"] === null ? null : readSearchSnippet(item["snippet"]),
        };
      }),
  });
}

function decodeEngine(engine: JsonObject): SearchEngine {
  return { engine: readString(engine, "engine"), features: readStringList(engine, "features") };
}

function readNullableCorpusVersion(text: string | null): CollectionVersionRef | null {
  return text === null ? null : decodeCorpusVersion(text);
}

function decodeCorpusVersion(text: string): CollectionVersionRef {
  const version = parseCollectionVersionRef(text);
  if (version === null) throw new JsonContractError("Expected a corpus version reference.");
  return version;
}

/** The path of a `<item id>@<blob id>#<segment path>` reference. */
function decodeSegmentPath(segment: string | null): string | null {
  if (segment === null) return null;
  const segmentPath = parseContentAddress(segment)?.segmentPath ?? null;
  if (segmentPath === null) throw new JsonContractError('Expected "segment" to be a segment reference.');
  return segmentPath;
}

/**
 * A snippet as the server writes it, its spans checked against its text. The server counts in
 * Unicode code points; JavaScript strings in UTF-16 units, so a character beyond the BMP (📜) counts
 * twice here and each offset is moved past those before it.
 */
export function readSearchSnippet(value: unknown): SearchSnippet {
  const snippet = readObject(value, "snippet");
  const text = readString(snippet, "text");
  const unitsBefore = [0];
  for (const character of text) unitsBefore.push((unitsBefore.at(-1) ?? 0) + character.length);
  const inUnits = (offset: number | undefined) => (offset === undefined ? undefined : unitsBefore[offset]);
  const matches = readArray(snippet["matches"], "snippet matches", (span) => {
    const [start, end] = readArray(span, "match span", (offset) => {
      if (typeof offset !== "number" || !Number.isInteger(offset) || offset < 0)
        throw new JsonContractError("Expected a match offset.");
      return offset;
    }).map(inUnits);
    if (start === undefined || end === undefined || end <= start)
      throw new JsonContractError("Expected a match span within the snippet.");
    return [start, end] as const;
  });
  return { text, matches };
}

function decodeHit(hit: JsonObject): CorpusSearchHit {
  return {
    corpusVersion: readCollectionVersionRef(hit, "corpus_version"),
    document: readDocumentVersionRef(hit, "document"),
    segmentPath: decodeSegmentPath(readNullableString(hit, "segment")),
    documentKey: readString(hit, "document_key"),
    shortKey: readNullableString(hit, "short_key"),
    unitPath: decodeSegmentPath(readNullableString(hit, "unit")),
    snippet: readSearchSnippet(hit["snippet"]),
    context: hit["context"] === null ? null : readSearchSnippet(hit["context"]),
    contextPath: decodeSegmentPath(readNullableString(hit, "context_segment")),
    attached: readAttachedForms(hit),
    byKey: readBoolean(hit, "by_key"),
  };
}
