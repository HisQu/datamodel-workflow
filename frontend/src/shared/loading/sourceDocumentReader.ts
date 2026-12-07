import { createContext, useContext } from "react";
import type { SourceDocument } from "../../api/content/sourcesApi";
import type { DocumentVersionRef } from "../references/contentReferences";

/**
 * Reads exact document versions and their names: the session's cache (Documents' `SourceDocumentProvider`), or
 * straight from the server. Here, below the features, so any view reads through the one session reader, even one the
 * Documents feature imports (check:entry-cycles).
 */
export interface SourceDocumentReader {
  read(reference: DocumentVersionRef, signal: AbortSignal): Promise<SourceDocument>;
  /** The document's name (`documentDisplayName`). */
  name(reference: DocumentVersionRef, signal: AbortSignal): Promise<string>;
  /** Call `listener` whenever the version or its name is read; returns the way to stop. */
  watch(reference: DocumentVersionRef, listener: () => void): () => void;
}

export const SourceDocumentContext = createContext<SourceDocumentReader | null>(null);

export function useSourceDocumentReader(): SourceDocumentReader {
  const documents = useContext(SourceDocumentContext);
  if (documents === null) {
    throw new Error("Reading source documents requires SourceDocumentProvider.");
  }
  return documents;
}
