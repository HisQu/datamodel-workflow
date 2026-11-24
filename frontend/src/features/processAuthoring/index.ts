/** Declared input labels shared by the authoring fields and the process graph displays. */
export { inputLabel } from "./steps/inputLabel";
/** An editor's unsaved draft, which its tab's guard asks about before it closes or moves. */
export { useUnsavedDraft } from "./draft/useUnsavedDraft";
/** The end of every form: a draft goes into a change set (AU-1), and the edit that saves an item at a change set's head. */
export { default as AddToChangeSet } from "./draft/AddToChangeSet";
export { itemEditAt } from "./draft/itemEdits";
