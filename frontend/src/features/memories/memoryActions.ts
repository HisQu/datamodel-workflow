import type { Memory, MemoryAction, MemoryState } from "../../api/threads/memoriesApi";

/** The catalogue's views, in the order of their tabs (memory.md MEM-7). */
export const CATALOGUE_STATES: readonly MemoryState[] = ["active", "proposed", "stale", "retired"];

/**
 * The actions a person may take on a memory: those its state allows (the server's state
 * machine, MEM-5) and the caller may take. Deleting is separate: any state, same right as
 * retiring.
 */
export function memoryActions(memory: Memory): readonly MemoryAction[] {
  switch (memory.state) {
    case "proposed":
      return memory.mayConfirm ? ["confirm", "discard"] : [];
    case "active":
      return memory.mayChange ? ["retire"] : [];
    case "stale":
      return memory.mayChange ? ["keep", "retire"] : [];
    case "retired":
      return memory.mayChange ? ["restore"] : [];
    case "discarded":
      return [];
  }
}

/** The first characters of a passage, for a catalogue row. */
export function passagePreview(text: string, limit = 200): string {
  return text.length <= limit ? text : `${text.slice(0, limit - 1).trimEnd()}…`;
}
