/**
 * Documents: the corpora, their documents, import and source connections. Code outside the
 * folder imports only what is exported here (DR-A-08).
 */
export { default as SourcesSidebar } from "./sidebar/SourcesSidebar";
export { default as CorpusSelectionProvider } from "./corpus/CorpusSelectionProvider";
export { default as DocumentVersionName } from "./document/DocumentVersionName";
export { default as TextWithStatements } from "./document/regest/TextWithStatements";
/** A reader's comments drawn on a document's text and added from words marked there. */
export type { TextComments } from "./document/parts/DocumentParts";
export type { PlacedStatement, RegestResult } from "../../vendor/regest-view";
export { SourceDocumentContext, useDocumentName, useSourceDocument } from "./document/useSourceDocument";
export { useDocumentLabel } from "./document/useDocumentLabel";
export { usePartName } from "./document/usePartName";
export { useSegmentNamer } from "./document/useSegmentNamer";
export { upstreamLink } from "./connections/upstreamLink";
/** The document reader without a cache, for a host that gives none (a test's). */
export { READ_THROUGH } from "./document/sourceDocumentCache";
