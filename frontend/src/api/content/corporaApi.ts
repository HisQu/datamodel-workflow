import type { CollectionVersionRef } from "../../shared/references/contentReferences";
import { enumMembers, type ApiSchema } from "../apiSchema";
import { jsonBody, requestJson, withQuery } from "../http/httpClient";
import { readArray, readBoolean, readObject, readOneOf, readString, type JsonObject } from "../http/jsonDecoding";
import { readCollectionVersionRef, readCollectionVersionSummary, readStringList, type CollectionVersionSummary } from "./contentDecoders";

/**
 * Corpora of a project: list, create, and import documents as new corpus versions
 * (FR-CORPUS-1 to 3; `docs/components/content.md` D-6, D-7). Creating and importing need
 * `propose_change` in the project.
 */

export type ImportMode = ApiSchema<"ImportMode">;

/**
 * A segmentation configuration as the user wrote it (`dmw-segmentation/1`). The server
 * checks it and answers `segmentation_configuration_invalid` with the reason.
 */
export type SegmentationConfigurationInput = JsonObject;

export interface CorpusSummary {
  readonly corpusId: string;
  readonly name: string;
  readonly latestVersion: CollectionVersionRef;
  /** The segmentation configuration of `latestVersion`. */
  readonly segmentation: SegmentationConfigurationInput;
  /** The kinds of segment below the document, shallowest first: what a search can be limited to (F141). */
  readonly segmentTypes: readonly string[];
  /** The kinds of segment that repeat, shallowest first: what a search hit can be instead of the whole document (#218). */
  readonly unitTypes: readonly string[];
  /** Whether `latestVersion` declares other ways to write its keys (`key_forms`), so its keys have a short form (F136). */
  readonly writesShortKeys: boolean;
  /** The corpus's own name for each kind of segment, by language (`segment_labels`), such as `subentry` → `de` → "Regest". */
  readonly segmentLabels: Readonly<Record<string, Readonly<Record<string, string>>>>;
}

export interface CorpusImportResult {
  readonly version: CollectionVersionRef;
  /** False if nothing changed; `version` is then the current one. */
  readonly createdVersion: boolean;
  readonly addedCount: number;
  readonly modifiedCount: number;
  readonly removedCount: number;
  readonly unchangedCount: number;
  readonly segmentationChanged: boolean;
}

/** The media type of a JSON Lines import body, one `{key, text, metadata}` per line. */
const JSON_LINES_MEDIA_TYPE = "application/x-ndjson";

export function listCorpora(projectId: string, signal?: AbortSignal): Promise<readonly CorpusSummary[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/corpora`,
    signal,
    decodeResponse: (body) => readArray(body, "corpora", (item) => decodeCorpus(readObject(item, "corpus"))),
  });
}

/** The project that holds a corpus (`GET /corpora/{corpus}`); needs `read_project` there. */
export function readCorpusProject(corpusId: string, signal?: AbortSignal): Promise<string> {
  return requestJson({
    method: "GET",
    path: `/corpora/${encodeURIComponent(corpusId)}`,
    signal,
    decodeResponse: (body) => readString(readObject(body, "corpus"), "project_id"),
  });
}

/** A corpus's versions, newest first. */
export function listCorpusVersions(corpusId: string, signal?: AbortSignal): Promise<readonly CollectionVersionSummary[]> {
  return requestJson({
    method: "GET",
    path: `/corpora/${encodeURIComponent(corpusId)}/versions`,
    signal,
    decodeResponse: (body) => readArray(body, "corpus versions", (item) => readCollectionVersionSummary(item, "corpus version")),
  });
}

/** Create a corpus; its first version holds no documents. */
export function createCorpus(
  projectId: string,
  name: string,
  segmentation: SegmentationConfigurationInput,
): Promise<CorpusSummary> {
  const body: Omit<ApiSchema<"CorpusCreationBody">, "segmentation"> & { segmentation: SegmentationConfigurationInput } = {
    name,
    segmentation,
  };
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/corpora`,
    body: jsonBody(body),
    decodeResponse: (response) => decodeCorpus(readObject(response, "corpus")),
  });
}

/**
 * Import a JSON Lines file as one new corpus version. `expectedVersion` is the corpus
 * version the user saw; a newer one makes the import fail with `content_version_conflict`.
 * A `newSegmentation` replaces the corpus's in the same version and re-segments every
 * document, also those not in the file.
 */
export function importJsonLines(
  corpusId: string,
  file: Blob,
  mode: ImportMode,
  expectedVersion: CollectionVersionRef,
  newSegmentation: SegmentationConfigurationInput | null,
): Promise<CorpusImportResult> {
  return requestJson({
    method: "POST",
    path: withQuery(`/corpora/${encodeURIComponent(corpusId)}/imports/json-lines`, {
      mode,
      expected_version: expectedVersion.commit,
      segmentation: newSegmentation === null ? null : JSON.stringify(newSegmentation),
    }),
    body: { kind: "file", content: file, contentType: JSON_LINES_MEDIA_TYPE },
    decodeResponse: decodeImportResult,
  });
}

/**
 * How the person's import into a corpus is written (Q-30): `direct` into a corpus without
 * documents or by its curator; else a `proposal` the corpus's curators decide.
 */
export type CorpusImportRoute = ApiSchema<"CorpusImportRoute">;
const CORPUS_IMPORT_ROUTES = enumMembers<CorpusImportRoute>({ direct: true, proposal: true });

export function readImportRoute(corpusId: string, signal?: AbortSignal): Promise<CorpusImportRoute> {
  return requestJson({
    method: "GET",
    path: `/corpora/${encodeURIComponent(corpusId)}/import-route`,
    signal,
    decodeResponse: (body) => readOneOf(readObject(body, "import route"), "route", CORPUS_IMPORT_ROUTES),
  });
}

/**
 * Propose a JSON Lines file as a corpus change set the corpus's curators merge or scrap, planned
 * on its latest version: the proposal's change set ID, or `null` if the file would change nothing.
 */
export function proposeJsonLines(
  corpusId: string,
  file: Blob,
  mode: ImportMode,
  title: string,
  newSegmentation: SegmentationConfigurationInput | null,
): Promise<string | null> {
  return requestJson({
    method: "POST",
    path: withQuery(`/corpora/${encodeURIComponent(corpusId)}/imports/json-lines`, {
      mode,
      proposal_title: title,
      segmentation: newSegmentation === null ? null : JSON.stringify(newSegmentation),
    }),
    body: { kind: "file", content: file, contentType: JSON_LINES_MEDIA_TYPE },
    decodeResponse: (body) => {
      const proposal = readObject(body, "import proposal");
      return proposal["proposed_change_set_id"] === null ? null : readString(proposal, "proposed_change_set_id");
    },
  });
}

function decodeCorpus(corpus: JsonObject): CorpusSummary {
  const segmentation = readObject(corpus["segmentation"], "segmentation");
  const keyForms = segmentation["key_forms"];
  return {
    corpusId: readString(corpus, "corpus_id"),
    name: readString(corpus, "name"),
    latestVersion: readCollectionVersionRef(corpus, "latest_version"),
    segmentation,
    segmentTypes: readStringList(corpus, "segment_types"),
    unitTypes: readStringList(corpus, "unit_types"),
    writesShortKeys: Array.isArray(keyForms) && keyForms.length > 0,
    segmentLabels: segmentLabelsOf(segmentation),
  };
}

function segmentLabelsOf(segmentation: JsonObject): Record<string, Record<string, string>> {
  const declared = segmentation["segment_labels"];
  if (declared === undefined) return {};
  const byType = readObject(declared, "segment_labels");
  return Object.fromEntries(Object.keys(byType).map((segmentType) => [
    segmentType,
    Object.fromEntries(readArray(byType[segmentType], segmentType, (label) => {
      const named = readObject(label, "segment label");
      return [readString(named, "language"), readString(named, "text")] as const;
    })),
  ]));
}

function decodeImportResult(body: unknown): CorpusImportResult {
  const result = readObject(body, "import result");
  return {
    version: readCollectionVersionRef(result, "version"),
    createdVersion: readBoolean(result, "created_version"),
    addedCount: readStringList(result, "added_item_ids").length,
    modifiedCount: readStringList(result, "modified_item_ids").length,
    removedCount: readStringList(result, "removed_item_ids").length,
    unchangedCount: readStringList(result, "unchanged_item_ids").length,
    segmentationChanged: readBoolean(result, "segmentation_changed"),
  };
}
