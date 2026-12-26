/**
 * Project items at one exact version (NFR-16): their page, and an item named as people read it
 * (authoring-ui.md AU-8), from the session's one name cache. Other features name an item with
 * `ItemReferenceName` under the shell's `ItemNameProvider`.
 */
export { default as ItemNameProvider } from "./ItemNameProvider";
export { default as ItemReferenceName } from "./ItemReferenceName";
/** A process item's lifecycle and what replaces it (PG-6), for a page or a change that shows it. */
export { default as CurrentItemLifecycle } from "./CurrentItemLifecycle";
export { default as ReplacementLine } from "./ReplacementLine";
export { isVersionReference } from "./itemReferences";
/** Where an item lives (F63): one mark and one wording for lists, pickers and item pages. */
export { default as ItemHomeMark } from "./home/ItemHomeMark";
export { default as ItemOrigin } from "./home/ItemOrigin";
export { itemHomeOf, useItemHomeText, type ItemHome } from "./home/itemHome";
export type { ItemNameCache } from "./itemNameCache";
export { ItemNameContext } from "./itemNameContext";
export { toolLanguage } from "./tool/toolFiles";
export { settingValueText } from "./tool/settingWords";
/** A competency question as people read it, for its review and its page; a cell of its exact result, for its form. */
export { default as QuestionContentView } from "./question/QuestionContentView";
export { expectedCell } from "./question/expectedCells";
/** Both versions of an item change, read together, for a review that compares them. */
export { useItemVersionPair } from "./changes/useItemVersionPair";
