/**
 * DMW's one search (P6; F20, F31, F38; `docs/components/content.md` D-16).
 *
 * `CorpusSearch` searches the project's corpora: a query in the search syntax, the corpora to
 * cover (all, or the ones left ticked), and the documents found with their best segment. The
 * host decides where a hit opens; the component neither routes nor starts work:
 *
 * ```tsx
 * <CorpusSearch projectId={projectId} onSelectHit={(hit) => { openDocument(hit.document, hit.segmentPath); }} />
 * ```
 *
 * The library's artifacts tab uses the same query field and syntax help through
 * `useArtifactSearch`, `ArtifactSearchControls` and `ArtifactResultList`.
 */
export { default as CorpusSearch, type CorpusSearchProps } from "./corpus/CorpusSearch";
export type { CorpusSearchHit } from "../../api/content/searchApi";
export { useArtifactSearch, type ArtifactSearch } from "./library/useArtifactSearch";
export { default as ArtifactSearchControls } from "./library/ArtifactSearchControls";
export { default as ArtifactResultList } from "./library/ArtifactResultList";
export { default as LibraryHitDetail } from "./library/LibraryHitDetail";
