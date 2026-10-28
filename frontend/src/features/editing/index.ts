/**
 * Edit what an agent or a person made where it is shown, then one Save or Discard for all
 * edits (F96). The session holds the edits; each view saves them through the owner of what
 * it shows (a term's change set proposal, an annotation set's item edits), never beside it.
 */
export { default as EditSessionBar } from "./EditSessionBar";
export { default as InlineTextEdit } from "./InlineTextEdit";
export type { StagedEdit, StagedEdits } from "./stagedEdits";
export { useEditSession, type EditSession } from "./useEditSession";
