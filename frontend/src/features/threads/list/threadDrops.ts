import type { PersonPlacementEvent } from "../../../api/threads/placementsApi";
import { orderKeyAssignments } from "./orderKeys";
import type { PlacedThread, ThreadSection, ThreadSections } from "./threadSections";

/**
 * What dragging a Thread in the sidebar does, as T3 Code's drop planner decides it (its
 * `Sidebar.logic`): onto Pinned it is pinned at that place, or the pins are reordered, with
 * T3 Code's order keys; onto Active a pinned, settled or snoozed Thread comes back (unpinned,
 * un-settled or woken) and Active stays ordered by activity, as T3 Code's is with its Working
 * shelf on; onto Settled it is settled. A working Thread doesn't move, nor does a drop into
 * Working or Snoozed. Pure: it names the placement changes, the list makes them.
 */
export type DropSection = Extract<ThreadSection, "pinned" | "active" | "settled">;

export interface DropTarget {
  readonly section: DropSection;
  /** For Pinned: the pin the Thread goes before; `null` for the end. */
  readonly beforeThreadId: string | null;
}

export interface PlacementChange {
  readonly threadId: string;
  readonly event: PersonPlacementEvent;
  readonly pinOrderKey?: string;
}

function sectionOf(sections: ThreadSections, threadId: string): { section: ThreadSection; thread: PlacedThread } | null {
  for (const section of Object.keys(sections) as ThreadSection[]) {
    const thread = sections[section].find((candidate) => candidate.summary.threadId === threadId);
    if (thread !== undefined) return { section, thread };
  }
  return null;
}

export function planThreadDrop(sections: ThreadSections, threadId: string, target: DropTarget): readonly PlacementChange[] {
  const found = sectionOf(sections, threadId);
  if (found === null || found.section === "working") return [];
  const { section, thread } = found;
  const pinned = thread.placement?.pinnedAt != null;
  switch (target.section) {
    case "settled":
      return section === "settled" || !thread.summary.canSettleOrSnooze ? [] : [{ threadId, event: "settle" }];
    case "active":
      return backToActive(section, threadId, pinned);
    case "pinned": {
      const others = sections.pinned.map((pin) => pin.summary.threadId).filter((id) => id !== threadId);
      const at = target.beforeThreadId === null ? -1 : others.indexOf(target.beforeThreadId);
      const order = at === -1 ? [...others, threadId] : [...others.slice(0, at), threadId, ...others.slice(at)];
      const current = sections.pinned.map((pin) => pin.summary.threadId);
      if (section === "pinned" && order.every((id, index) => id === current[index])) return [];
      const keys = new Map(sections.pinned.map((pin) => [pin.summary.threadId, pin.placement?.pinOrderKey ?? null]));
      return orderKeyAssignments(order, keys, threadId).map((assignment) => ({
        threadId: assignment.id,
        event: "pin" as const,
        pinOrderKey: assignment.orderKey,
      }));
    }
  }
}

/** Onto Active: a pinned, settled or snoozed Thread comes back; Active itself keeps its order. */
function backToActive(section: Exclude<ThreadSection, "working">, threadId: string, pinned: boolean): readonly PlacementChange[] {
  switch (section) {
    case "pinned":
      return [{ threadId, event: "unpin" }];
    case "settled":
      return [{ threadId, event: "unsettle" }];
    case "snoozed":
      return [{ threadId, event: "wake" }, ...(pinned ? [{ threadId, event: "unpin" as const }] : [])];
    case "active":
      return [];
  }
}

/** Alt+↑ / Alt+↓ on a pin: the same as dragging it one place up or down (keyboard reordering). */
export function planPinMove(sections: ThreadSections, threadId: string, direction: "up" | "down"): readonly PlacementChange[] {
  const pins = sections.pinned.map((pin) => pin.summary.threadId);
  const index = pins.indexOf(threadId);
  if (index === -1) return [];
  if (direction === "up") {
    return index === 0 ? [] : planThreadDrop(sections, threadId, { section: "pinned", beforeThreadId: pins[index - 1] ?? null });
  }
  if (index === pins.length - 1) return [];
  return planThreadDrop(sections, threadId, { section: "pinned", beforeThreadId: pins[index + 2] ?? null });
}
