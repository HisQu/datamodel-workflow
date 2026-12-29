import { toUiError } from "../../errors/uiError";
import { createChangeSignal } from "../../shared/state/changeSignal";
import { refusedForPassages } from "./memoryActions";

/**
 * "Memories changed here" (ADR-0031 D5): a memory was kept, confirmed or discarded, so the
 * Thread it was kept from reads its list again, also in the other pane, which is another
 * window of this origin (WA-10). The change signal carries it there; it carries no memory
 * data, only the signal.
 */
const memories = createChangeSignal("memories");

export function notifyMemoriesChanged(): void {
  memories.notify();
}

export const onMemoriesChanged = memories.subscribe;

/**
 * Waits for a decision on a memory and announces it; one refused for a missing passage too, so every view of the memory
 * reads its passages and actions again.
 */
export async function announceDecision(decision: Promise<unknown>): Promise<void> {
  try {
    await decision;
  } catch (caught) {
    if (refusedForPassages(toUiError(caught))) notifyMemoriesChanged();
    throw caught;
  }
  notifyMemoriesChanged();
}
