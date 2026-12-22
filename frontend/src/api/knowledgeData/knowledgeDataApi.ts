import { browserApiUrl } from "../http/apiConfiguration";
import { requestJson, withQuery } from "../http/httpClient";
import { readArray, readInteger, readObject } from "../http/jsonDecoding";
import { parseResultKey } from "../../shared/references/threadReferences";
import {
  readDataset,
  readDatasetVersion,
  readAcceptanceStep,
  readExtraction,
  readExtractionSummary,
  type AcceptanceStep,
  type CurationState,
  type Dataset,
  type DatasetVersion,
  type Extraction,
  type ExtractionSummary,
  type PackageFormat,
} from "./knowledgeDataDecoders";
import { readDocumentResult, readTermUse, type DocumentResult, type TermUse } from "./lensDecoders";

/**
 * Knowledge data (`docs/components/knowledge-data.md`): extraction results and their
 * curation, datasets with immutable versions and their byte-stable packages. Releasing and
 * ResearchSpace are in `releasesApi.ts`.
 */

export const project = (projectId: string): `/${string}` => `/projects/${encodeURIComponent(projectId)}`;
const extraction = (source: string, suffix = ""): `/${string}` => {
  const key = parseResultKey(source);
  if (key === null) throw new Error(`Not a result key: ${source}`);
  const path =
    `/knowledge-data/extractions/${encodeURIComponent(key.entry.threadId)}/${String(key.entry.number)}${suffix}` as const;
  return key.revision === 0 ? path : `${path}?revision=${String(key.revision)}`;
};
const dataset = (datasetId: string): `/${string}` => `/datasets/${encodeURIComponent(datasetId)}`;
export const version = (datasetId: string, number: number): `/${string}` =>
  `${dataset(datasetId)}/versions/${String(number)}`;

export const items =
  <T>(read: (item: unknown) => T) =>
  (body: unknown) =>
    readArray(readObject(body, "list")["items"], "items", read);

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

/** The results these Runs recorded, oldest first: what a reading round opened from the Runs list reads. */
export function listRunResults(
  projectId: string,
  runs: readonly string[],
  signal?: AbortSignal,
): Promise<ExtractionSummary[]> {
  return requestJson({
    method: "GET",
    path: withQuery(`${project(projectId)}/knowledge-data/extractions`, { runs }),
    signal,
    decodeResponse: items(readExtractionSummary),
  });
}

/** The results the caller may start a run deciding now, newest first: what "Accept the knowledge data" offers to pick (A8). */
export function listDecidableResults(projectId: string, signal?: AbortSignal): Promise<ExtractionSummary[]> {
  return requestJson({
    method: "GET",
    path: withQuery(`${project(projectId)}/knowledge-data/extractions`, { decidable: "true" }),
    signal,
    decodeResponse: items(readExtractionSummary),
  });
}

/** What was recorded on any version of a document, both kinds, every state, newest first (the Documents lens). */
export function listDocumentResults(
  projectId: string,
  documentId: string,
  signal?: AbortSignal,
): Promise<DocumentResult[]> {
  return requestJson({
    method: "GET",
    path: `${project(projectId)}/knowledge-data/documents/${encodeURIComponent(documentId)}/extractions`,
    signal,
    decodeResponse: items(readDocumentResult),
  });
}

/** The instance-data results that use a term, as a class or as a property (the term lens). */
export function listTermUses(projectId: string, iri: string, signal?: AbortSignal): Promise<TermUse[]> {
  return requestJson({
    method: "GET",
    path: withQuery(`${project(projectId)}/knowledge-data/term-uses`, { iri }),
    signal,
    decodeResponse: items(readTermUse),
  });
}

/** D's key for the result recorded at an entry: of the Run that stores the entry, a fork's parent's for an inherited one. */
export function entryResultKey(storedIn: string, entry: number): string {
  return `${storedIn}#${String(entry)}`;
}

export async function getExtraction(source: string, signal?: AbortSignal): Promise<Extraction> {
  return requestJson({ method: "GET", path: extraction(source), signal, decodeResponse: readExtraction });
}

/**
 * The step that decides the result (ADR-0026 slice 3a): its acceptance step, started now for
 * a curator if none was asked for it. A result is accepted or rejected only there.
 */
export async function openReview(source: string): Promise<AcceptanceStep> {
  return requestJson({ method: "POST", path: extraction(source, "/review"), decodeResponse: readAcceptanceStep });
}

/** An output of a Run whose recording as knowledge data failed and is still unrecorded (K-2): the server's list. */
export interface UnrecordedOutput {
  /** The problem entry that says the recording failed. */
  readonly problemEntry: number;
  /** The entry that completes the output, the one recorded again. */
  readonly outputEntry: number;
}

const run = (threadId: string): `/${string}` => `/threads/${encodeURIComponent(threadId)}`;

export function listUnrecordedOutputs(threadId: string, signal?: AbortSignal): Promise<UnrecordedOutput[]> {
  return requestJson({
    method: "GET",
    path: `${run(threadId)}/knowledge-data/unrecorded`,
    signal,
    decodeResponse: items((item) => {
      const output = readObject(item, "unrecorded output");
      return { problemEntry: readInteger(output, "problem_entry"), outputEntry: readInteger(output, "output_entry") };
    }),
  });
}

/**
 * Record the output entry `outputEntry` completes as knowledge data again; the same output twice gives its first
 * record.
 */
export function recordOutputAgain(threadId: string, outputEntry: number): Promise<Extraction> {
  return requestJson({
    method: "POST",
    path: `${run(threadId)}/entries/${String(outputEntry)}/knowledge-data`,
    decodeResponse: readExtraction,
  });
}

export function listDatasets(projectId: string, signal?: AbortSignal): Promise<Dataset[]> {
  return requestJson({
    method: "GET",
    path: `${project(projectId)}/datasets`,
    signal,
    decodeResponse: items(readDataset),
  });
}

export function getDataset(datasetId: string, signal?: AbortSignal): Promise<Dataset> {
  return requestJson({ method: "GET", path: dataset(datasetId), signal, decodeResponse: readDataset });
}

export function getDatasetVersion(datasetId: string, number: number, signal?: AbortSignal): Promise<DatasetVersion> {
  return requestJson({ method: "GET", path: version(datasetId, number), signal, decodeResponse: readDatasetVersion });
}

/** The address of a version's accepted results as nanopublications (TriG), downloaded the same way. */
export function nanopublicationsUrl(datasetId: string, number: number): string {
  return browserApiUrl(`${version(datasetId, number)}/nanopublications`);
}

/** The address of a version's package; the browser downloads it with the session cookie. */
export function packageUrl(datasetId: string, number: number, format: PackageFormat): string {
  return browserApiUrl(withQuery(`${version(datasetId, number)}/package`, { format }));
}
