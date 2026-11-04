/**
 * Knowledge data: a project's accepted results and their releases. Code outside the folder
 * imports only what is exported here (DR-A-08).
 */
export { RELEASE_ACTION } from "./releases/releasePermission";
/** The one view of instance data (F154), and a set not recorded as a result as it draws it. */
export { default as ABoxView } from "./abox/ABoxView";
export { default as TermLink } from "./abox/TermLink";
export { proposedStatements, type UnrecordedInstanceData } from "./abox/aboxViewModel";
