/**
 * A palette item dragged onto the graph (AU-6): a step or a Workflow version. The drag
 * carries it as JSON under the editor's own type, so nothing else dropped there is taken.
 */
export interface PaletteItem {
  readonly kind: "step" | "workflow";
  readonly reference: string;
  readonly name: string;
}

const DRAG_TYPE = "application/x-dmw-process-item";

export function writePaletteDrag(transfer: DataTransfer, item: PaletteItem): void {
  transfer.setData(DRAG_TYPE, JSON.stringify(item));
  transfer.effectAllowed = "copy";
}

export function readPaletteDrag(transfer: DataTransfer): PaletteItem | null {
  const text = transfer.getData(DRAG_TYPE);
  if (text === "") {
    return null;
  }
  try {
    const value: unknown = JSON.parse(text);
    if (typeof value !== "object" || value === null) {
      return null;
    }
    const { kind, reference, name } = value as Record<string, unknown>;
    return (kind === "step" || kind === "workflow") && typeof reference === "string" && typeof name === "string" ? { kind, reference, name } : null;
  } catch {
    return null;
  }
}
