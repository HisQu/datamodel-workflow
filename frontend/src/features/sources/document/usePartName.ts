import { parseContentAddress, type DocumentVersionRef } from "../../../shared/references/contentReferences";
import { useDocumentLabel } from "./useDocumentLabel";
import { useSegmentNamer } from "./useSegmentNamer";

/**
 * A document version, or one part of it (`<id>@<version>#<segment path>`), as people read it: "10700441", or
 * "10700441, Head" for a part. "Document" stands in until the name is read, or if it cannot be.
 */
export function usePartName(reference: string): {
  readonly name: string;
  readonly version: DocumentVersionRef | null;
  readonly segmentPath: string | null;
} {
  const address = parseContentAddress(reference);
  const document = address?.document;
  const version: DocumentVersionRef | null =
    document?.version == null ? null : { documentId: document.documentId, version: document.version };
  const segmentPath = address?.segmentPath ?? null;
  const documentName = useDocumentLabel(version);
  const segmentDisplayName = useSegmentNamer();
  return {
    name: segmentPath === null ? documentName : `${documentName}, ${segmentDisplayName(segmentPath)}`,
    version,
    segmentPath,
  };
}
