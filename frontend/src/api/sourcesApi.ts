import { rejectUntilAvailable } from "../errors/uiError";

/**
 * Source documents of the project's corpus (FR-CORPUS-1 to 4), read by `ID @ version`.
 *
 * Arrives in milestone M1. Until then every operation rejects with `featureUnavailable`.
 * The types are what the Source views render; M1 maps the server's contract onto them.
 */

/** A document as the address bar names it. `version` is `null` for "the latest version". */
export interface DocumentAddress {
  readonly documentId: string;
  readonly version: string | null;
}

/** One exact document version: the reference every link and result carries (NFR-16). */
export interface DocumentVersionRef {
  readonly documentId: string;
  readonly version: string;
}

export interface SourceDocumentSummary {
  readonly documentId: string;
  readonly latestVersion: string;
  readonly versionCount: number;
}

export interface SourceDocumentListPage {
  readonly documents: readonly SourceDocumentSummary[];
  /** Pass to `listSourceDocuments` for the next page; `null` on the last page. */
  readonly nextPageCursor: string | null;
}

export interface DocumentSegment {
  /** The segment path of the server's segment reference, for example `subentry.2`. */
  readonly segmentPath: string;
  readonly text: string;
}

export interface SourceDocument {
  readonly ref: DocumentVersionRef;
  readonly fullText: string;
  readonly segments: readonly DocumentSegment[];
}

export interface DocumentNeighbours {
  readonly previousDocumentId: string | null;
  readonly nextDocumentId: string | null;
}

export function listSourceDocuments(
  _query: { readonly cursor: string | null },
  _signal?: AbortSignal,
): Promise<SourceDocumentListPage> {
  return rejectUntilAvailable("sourceDocuments");
}

export function readSourceDocument(
  _address: DocumentAddress,
  _signal?: AbortSignal,
): Promise<SourceDocument> {
  return rejectUntilAvailable("sourceDocuments");
}

export function readDocumentNeighbours(
  _documentId: string,
  _signal?: AbortSignal,
): Promise<DocumentNeighbours> {
  return rejectUntilAvailable("sourceDocuments");
}

export function pickRandomDocument(): Promise<SourceDocumentSummary> {
  return rejectUntilAvailable("sourceDocuments");
}
