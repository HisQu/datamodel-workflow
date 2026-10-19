import { UiErrorException } from "../../errors/uiError";
import {
  formatDocumentVersionRef,
  type CollectionVersionRef,
  type DocumentVersionRef,
} from "../../shared/references/contentReferences";
import { requestJson, withQuery } from "../http/httpClient";
import { readArray, readInteger, readObject, readString, readStringRecord } from "../http/jsonDecoding";
import { readDocumentVersionRef, readSegmentTree } from "./contentDecoders";
import { listCorpora } from "./corporaApi";
import { listLeafSegments, type DocumentSegment } from "./documentSegments";

/**
 * Source documents of a project's corpora (FR-CORPUS-1 to 4), read by `ID @ version`.
 * Routes: `server/src/dmw/api/routes/content/` (`corpora.py`, `references.py`).
 */

export type { DocumentSegment } from "./documentSegments";

export interface SourceDocumentSummary {
  readonly ref: DocumentVersionRef;
  /** The document's name from the import, such as `3/57`. */
  readonly key: string;
}

export interface SourceDocumentListPage {
  readonly corpusVersion: CollectionVersionRef;
  readonly totalDocumentCount: number;
  readonly documents: readonly SourceDocumentSummary[];
}

export interface SourceDocument {
  readonly ref: DocumentVersionRef;
  readonly key: string;
  readonly metadata: Readonly<Record<string, string>>;
  readonly fullText: string;
  readonly segments: readonly DocumentSegment[];
}

/** One segment of an exact document version, opened by its segment reference. */
export interface SegmentVersion {
  /** `<item id>@<blob id>#<segment path>`. */
  readonly reference: string;
  readonly segmentType: string;
  readonly text: string;
}

export interface DocumentListQuery {
  readonly corpusVersion: CollectionVersionRef;
  readonly offset: number;
  readonly limit: number;
}

/** The largest page the scan for a document's latest version asks for (server default limit). */
const SCAN_PAGE_SIZE = 500;

/** One page of a corpus version's documents, in creation order. */
export function listSourceDocuments(query: DocumentListQuery, signal?: AbortSignal): Promise<SourceDocumentListPage> {
  const { corpusVersion, offset, limit } = query;
  return requestJson({
    method: "GET",
    path: withQuery(
      `/corpora/${encodeURIComponent(corpusVersion.collectionId)}/versions/${encodeURIComponent(corpusVersion.commit)}/documents`,
      { offset, limit },
    ),
    signal,
    decodeResponse: (body) => {
      const listing = readObject(body, "document listing");
      return {
        corpusVersion,
        totalDocumentCount: readInteger(listing, "total_document_count"),
        documents: readArray(listing["documents"], "documents", (item) => {
          const entry = readObject(item, "document listing entry");
          return { ref: readDocumentVersionRef(entry, "reference"), key: readString(entry, "key") };
        }),
      };
    },
  });
}

export function readSourceDocument(reference: DocumentVersionRef, signal?: AbortSignal): Promise<SourceDocument> {
  return requestJson({
    method: "GET",
    path: `/content/documents/${encodeURIComponent(formatDocumentVersionRef(reference))}`,
    signal,
    decodeResponse: (body) => {
      const document = readObject(body, "document");
      const fullText = readString(document, "text");
      return {
        ref: readDocumentVersionRef(document, "reference"),
        key: readString(document, "key"),
        metadata: readStringRecord(document, "metadata"),
        fullText,
        segments: listLeafSegments(fullText, readSegmentTree(document["segments"])),
      };
    },
  });
}

export function readSegment(
  reference: DocumentVersionRef,
  segmentPath: string,
  signal?: AbortSignal,
): Promise<SegmentVersion> {
  // The path's `/` separate its steps; the server reads the rest of the URL as the path.
  const encodedPath = segmentPath.split("/").map(encodeURIComponent).join("/");
  return requestJson({
    method: "GET",
    path: `/content/documents/${encodeURIComponent(formatDocumentVersionRef(reference))}/segments/${encodedPath}`,
    signal,
    decodeResponse: (body) => {
      const segment = readObject(body, "segment");
      return {
        reference: readString(segment, "reference"),
        segmentType: readString(segment, "segment_type"),
        text: readString(segment, "text"),
      };
    },
  });
}

/**
 * The latest version of a document named by its ID only: the version in the newest version
 * of the project corpus that holds it. The server has no route for this yet, so the
 * project's corpora are scanned page by page; `invalidAddress` if no corpus has it.
 */
export async function findLatestDocumentVersion(
  projectId: string,
  documentId: string,
  signal?: AbortSignal,
): Promise<DocumentVersionRef> {
  for (const corpus of await listCorpora(projectId, signal)) {
    for (let offset = 0; ; offset += SCAN_PAGE_SIZE) {
      const page = await listSourceDocuments({ corpusVersion: corpus.latestVersion, offset, limit: SCAN_PAGE_SIZE }, signal);
      const match = page.documents.find((document) => document.ref.documentId === documentId);
      if (match !== undefined) {
        return match.ref;
      }
      if (offset + SCAN_PAGE_SIZE >= page.totalDocumentCount) {
        break;
      }
    }
  }
  throw new UiErrorException({ kind: "invalidAddress", address: documentId });
}

/** A document chosen at random from a corpus version of `totalDocumentCount` documents. */
export async function pickRandomDocument(
  corpusVersion: CollectionVersionRef,
  totalDocumentCount: number,
): Promise<SourceDocumentSummary | null> {
  if (totalDocumentCount === 0) {
    return null;
  }
  const offset = Math.floor(Math.random() * totalDocumentCount);
  const page = await listSourceDocuments({ corpusVersion, offset, limit: 1 });
  return page.documents[0] ?? null;
}
