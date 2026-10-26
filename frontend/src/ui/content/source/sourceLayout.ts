/** About one line of the editor's 12px monospace, with its padding. */
const LINE_HEIGHT_PX = 18;
const EDITOR_PADDING_PX = 24;

/** The editor's height for a text: its lines, between a floor and the given ceiling. */
export function editorHeight(text: string, maxHeight: number, minHeight = 120): number {
  const lines = text === "" ? 1 : text.split("\n").length;
  return Math.min(maxHeight, Math.max(minHeight, lines * LINE_HEIGHT_PX + EDITOR_PADDING_PX));
}
