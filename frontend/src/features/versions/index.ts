/**
 * Versions: readable version labels, version lists, merges and Workflow edits (ADR-0033). Code
 * outside the folder imports only what is exported here (DR-A-08).
 */
export { labelOf, useVersionLabels } from "./labels/useVersionLabels";
export { default as ContentVersionName } from "./labels/ContentVersionName";
