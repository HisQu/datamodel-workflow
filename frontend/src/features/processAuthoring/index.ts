/** Declared input labels shared by the authoring fields and the process graph displays. */
export { inputLabel } from "./steps/inputLabel";
/** An editor's unsaved draft, which its tab's guard asks about before it closes or moves. */
export { useUnsavedDraft } from "./draft/useUnsavedDraft";
/** The end of every form: a draft goes into a change set (AU-1), and the edit that saves an item at a change set's head. */
export { default as AddToChangeSet } from "./draft/AddToChangeSet";
export { itemEditAt } from "./draft/itemEdits";
/** The frame of every authoring form, which the graph editor's new Workflow shares. */
export { default as AuthoringPage } from "./AuthoringPage";
/** A new tool, written by hand as its file (P-2). */
export { default as NewToolPage } from "./tools/NewToolPage";
export type { ItemTarget } from "./draft/itemEdits";
export { targetCopyDestination, useCopyDestination, useProjectName } from "./draft/useCopyDestination";
export { changeSetName, saveWording } from "./draft/saveWording";
