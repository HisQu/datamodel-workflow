import type { PaletteItem } from "../edit/paletteDrag";
import type { Binding, WorkflowRole } from "../model/workflowDraft";

/**
 * What the Workflow canvas does in edit mode (authoring-ui.md AU-6; component audit G10):
 * the editor's gestures, each of which becomes one draft action, and the marks its cards
 * show. The read view passes none, and the same canvas, card and ports draw both.
 */
export interface CanvasEditing {
  /** The step the inspector shows, by key. */
  readonly selectedKey: string | null;
  /** A card's name selects its step for the inspector. */
  readonly onSelect: (key: string) => void;
  /** Problems the server or the editor found, by step key. */
  readonly problemsByKey: ReadonlyMap<string, number>;
  /** Steps new in the draft or pinned to another version than the base. */
  readonly changedKeys: ReadonlySet<string>;
  /** A part dragged onto an input slot. */
  readonly onBind: (key: string, slot: string, from: Binding) => void;
  /** A main step dragged along the row: it now runs before `before`, or last. */
  readonly onMove: (key: string, before: string | null) => void;
  /** An item dropped from the palette: above the pipeline it is an input step. */
  readonly onDropItem: (item: PaletteItem, role: WorkflowRole) => void;
}

/** The editor's marks on one of the Workflow's own steps, and what its name does. */
export interface EditMarks {
  readonly selected: boolean;
  readonly problemCount: number;
  readonly changed: boolean;
  /** Selects the step for the inspector, which stands in for the card's settings. */
  readonly select: () => void;
}
