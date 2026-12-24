/**
 * Change sets as the web app proposes into them. Code outside the folder imports only what is
 * exported here.
 */
/** One commit's edits, built for the head they apply to. */
export type { CommitBuilder } from "./changeSetChoice";
/** What a form saved itself, so that it can save again without undoing another's change (content.md D-17). */
export { OwnSaves } from "./ownSaves";
