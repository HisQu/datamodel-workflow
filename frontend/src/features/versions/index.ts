/**
 * Versions: readable version labels, version lists, merges and Workflow edits (ADR-0033). Code
 * outside the folder imports only what is exported here (DR-A-08).
 */
export { labelOf, useVersionLabels } from "./labels/useVersionLabels";
export { default as ContentVersionName } from "./labels/ContentVersionName";
export { useContentVersionName } from "./labels/useContentVersionName";
/** A version as a choice in a list: its label, its time and its marks. */
export { reasonsText, versionOptionText } from "./labels/versionText";
/** What a merge confirms of DMW's proposed versions: none changed, or the person's choices. */
export { confirmedBumps, NO_CHANGED_BUMPS } from "./merge/versionConfirmation";
