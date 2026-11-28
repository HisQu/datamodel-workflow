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
export type { ItemNameCache } from "./itemNameCache";
export { ItemNameContext } from "./itemNameContext";
export { toolLanguage } from "./tool/toolFiles";
