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
 * The search carries the attached-data filters (F88, F91); a host that lists documents too
 * (the Documents sidebar) holds the filter and passes it in, so its lists follow it, and
 * shows each document's most developed form with `AttachedStatus`.
 *
 * `LibraryPicker` searches the library's items in the same syntax, filtered by kind or
 * artifact type, where an item is chosen (F38): it hands the pick to its host:
 *
 * ```tsx
 * <LibraryPicker projectId={projectId} kinds={ARTIFACTS} buttonLabel={t("…")} searchLabel={t("…")} onPick={(item) => { use(item.reference); }} />
 * ```
 */
export { narrowingCount } from "./attached/attachedFilter";
export { default as AttachedStatus } from "./attached/AttachedStatus";
export { default as CorpusSearch, type CorpusSearchProps } from "./corpus/CorpusSearch";
export { findDocumentByKey } from "./corpus/documentByKey";
export type { CorpusSearchHit } from "../../api/content/searchApi";
export type { LibrarySearchItem } from "../../api/content/searchApi";
export { default as LibraryPicker } from "./picker/LibraryPicker";
