import { createChangeSignal } from "../../shared/state/changeSignal";

/**
 * "Memories changed here" (ADR-0031 D5): a memory was kept, confirmed or discarded, so the
 * Thread it was kept from reads its list again, also in the other pane, which is another
 * window of this origin (WA-10). The channel carries no memory data, only the signal.
 */
const CHANNEL = "dmw.memories";
const local = createChangeSignal();
const channel = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel(CHANNEL);
channel?.addEventListener("message", () => { local.notify(); });

export function notifyMemoriesChanged(): void {
  local.notify();
  channel?.postMessage("changed");
}

export const onMemoriesChanged = local.subscribe;
