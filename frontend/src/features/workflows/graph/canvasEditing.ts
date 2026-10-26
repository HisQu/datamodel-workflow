import type { Binding } from "../model/workflowDraft";

/**
 * What the Workflow canvas does in edit mode (authoring-ui.md AU-6; component audit G10):
 * the editor's gestures, each of which becomes one draft action, and what its cards mark.
 * The read view passes none, and the same canvas, card and ports draw both; what a card
 * offers is decided from this at the canvas's boundary (`cardInteraction`).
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
  /**
   * Something dropped on the canvas, above the pipeline or onto it. The editor reads what
   * it is (a palette item, `paletteDrag`) and what it becomes; `true` if it took the drop.
   */
  readonly onDrop: (transfer: DataTransfer, place: CanvasPlace) => boolean;
}

/** Where on the canvas a drop landed: in the band above the pipeline, or at the pipeline. */
export type CanvasPlace = "above_pipeline" | "pipeline";
