import type { CollectionVersionRef } from "../../shared/references/contentReferences";
import type { ApiSchema } from "../apiSchema";
import { jsonBody, requestJson } from "../http/httpClient";
import { readArray, readObject, readString, type JsonObject } from "../http/jsonDecoding";
import {
  readCollectionVersionRef,
  readCollectionVersionSummary,
  readStringList,
  type CollectionVersionSummary,
} from "./contentDecoders";

/**
 * Corpora of a project: list and create them (FR-CORPUS-1 to 3; `docs/components/content.md`
 * D-6). Creating needs `propose_change` in the project. Files are imported through the
 * corpus's upload source and its import Run (`hostingApi.uploadDocuments`, D-18).
 */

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
export function listCorpusVersions(
  corpusId: string,
  signal?: AbortSignal,
): Promise<readonly CollectionVersionSummary[]> {
  return requestJson({
    method: "GET",
    path: `/corpora/${encodeURIComponent(corpusId)}/versions`,
    signal,
    decodeResponse: (body) =>
      readArray(body, "corpus versions", (item) => readCollectionVersionSummary(item, "corpus version")),
  });
}

/** Create a corpus; its first version holds no documents. */
export function createCorpus(
  projectId: string,
  name: string,
  segmentation: SegmentationConfigurationInput,
): Promise<CorpusSummary> {
  const body: Omit<ApiSchema<"CorpusCreationBody">, "segmentation"> & { segmentation: SegmentationConfigurationInput } =
    {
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
  return Object.fromEntries(
    Object.keys(byType).map((segmentType) => [
      segmentType,
      Object.fromEntries(
        readArray(byType[segmentType], segmentType, (label) => {
          const named = readObject(label, "segment label");
          return [readString(named, "language"), readString(named, "text")] as const;
        }),
      ),
    ]),
  );
}
