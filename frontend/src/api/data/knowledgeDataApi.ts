import { apiUrl } from "../http/apiConfiguration";
import { jsonBody, requestJson, withQuery } from "../http/httpClient";
import { readArray, readObject } from "../http/jsonDecoding";
import {
  readDataset,
  readDatasetVersion,
  readExportRecord,
  readExportTarget,
  readExtraction,
  readExtractionSummary,
  type CurationDecisionKind,
  type CurationState,
  type Dataset,
  type DatasetMetadata,
  type DatasetVersion,
  type ExportRecord,
  type ExportTarget,
  type Extraction,
  type ExtractionSummary,
  type PackageFormat,
} from "./knowledgeDataDecoders";

/**
 * Knowledge data (`docs/components/knowledge-data.md`): extraction results and their
 * curation, datasets with immutable versions, their byte-stable packages, and exports.
 */

const project = (projectId: string): `/${string}` => `/projects/${encodeURIComponent(projectId)}`;
const extraction = (source: string, suffix = ""): `/${string}` => {
  const [threadId = "", entry = ""] = source.split("#");
  const [number = "", revision] = entry.split("/r");
  const path = `/knowledge-data/extractions/${encodeURIComponent(threadId)}/${encodeURIComponent(number)}${suffix}` as const;
  return revision === undefined ? path : `${path}?revision=${encodeURIComponent(revision)}`;
};
const dataset = (datasetId: string): `/${string}` => `/datasets/${encodeURIComponent(datasetId)}`;
const version = (datasetId: string, number: number): `/${string}` => `${dataset(datasetId)}/versions/${String(number)}`;

const items = <T>(read: (item: unknown) => T) => (body: unknown) => readArray(readObject(body, "list")["items"], "items", read);

function metadataBody(metadata: DatasetMetadata): unknown {
  return { title: metadata.title, description: metadata.description, licence: metadata.licence, keywords: metadata.keywords };
}

export function listExtractions(
  projectId: string,
  state: CurationState | null,
  signal?: AbortSignal,
): Promise<ExtractionSummary[]> {
  return requestJson({
    method: "GET",
    path: withQuery(`${project(projectId)}/knowledge-data/extractions`, { state }),
    signal,
    decodeResponse: items(readExtractionSummary),
  });
}

export function getExtraction(source: string, signal?: AbortSignal): Promise<Extraction> {
  return requestJson({ method: "GET", path: extraction(source), signal, decodeResponse: readExtraction });
}

export function decideOnExtraction(source: string, kind: Extract<CurationDecisionKind, "accept" | "reject">, comment: string): Promise<Extraction> {
  return requestJson({
    method: "POST",
    path: extraction(source, "/decisions"),
    body: jsonBody({ kind, comment }),
    decodeResponse: readExtraction,
  });
}

export function listDatasets(projectId: string, signal?: AbortSignal): Promise<Dataset[]> {
  return requestJson({ method: "GET", path: `${project(projectId)}/datasets`, signal, decodeResponse: items(readDataset) });
}

export function createDataset(projectId: string, metadata: DatasetMetadata): Promise<Dataset> {
  return requestJson({
    method: "POST",
    path: `${project(projectId)}/datasets`,
    body: jsonBody(metadataBody(metadata)),
    decodeResponse: readDataset,
  });
}

export function getDataset(datasetId: string, signal?: AbortSignal): Promise<Dataset> {
  return requestJson({ method: "GET", path: dataset(datasetId), signal, decodeResponse: readDataset });
}

export function updateDataset(datasetId: string, metadata: DatasetMetadata): Promise<Dataset> {
  return requestJson({ method: "PATCH", path: dataset(datasetId), body: jsonBody(metadataBody(metadata)), decodeResponse: readDataset });
}

/** Freeze exactly these accepted results into the next version; `expectedLatest` guards a race. */
export function createDatasetVersion(datasetId: string, members: readonly string[], expectedLatest: number): Promise<DatasetVersion> {
  return requestJson({
    method: "POST",
    path: `${dataset(datasetId)}/versions`,
    body: jsonBody({ members, expected_latest_version: expectedLatest }),
    decodeResponse: readDatasetVersion,
  });
}

export function getDatasetVersion(datasetId: string, number: number, signal?: AbortSignal): Promise<DatasetVersion> {
  return requestJson({ method: "GET", path: version(datasetId, number), signal, decodeResponse: readDatasetVersion });
}

/** The address of a version's package; the browser downloads it with the session cookie. */
export function packageUrl(datasetId: string, number: number, format: PackageFormat): string {
  return apiUrl(withQuery(`${version(datasetId, number)}/package`, { format }));
}

export function listExportTargets(signal?: AbortSignal): Promise<ExportTarget[]> {
  return requestJson({ method: "GET", path: "/knowledge-data/export-targets", signal, decodeResponse: items(readExportTarget) });
}

export function exportDatasetVersion(datasetId: string, number: number, targetId: string): Promise<ExportRecord> {
  return requestJson({
    method: "POST",
    path: `${version(datasetId, number)}/exports`,
    body: jsonBody({ target_id: targetId }),
    decodeResponse: readExportRecord,
  });
}

export function listExports(datasetId: string, number: number, signal?: AbortSignal): Promise<ExportRecord[]> {
  return requestJson({ method: "GET", path: `${version(datasetId, number)}/exports`, signal, decodeResponse: items(readExportRecord) });
}
