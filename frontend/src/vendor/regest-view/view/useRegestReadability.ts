import { useCallback, useReducer } from "react";
import { setStoredString, useStoredString } from "../host";
import { useDetailLevel } from "../statements/detailLevel";

/** The parts whose entities are marked, by part key; Daniel's viewer starts with none. */
export type EntityParts = ReadonlySet<string>;

/** What the master box shows of the parts: all marked, none, or some (a mixed box). */
export type EntityPartsShown = "all" | "none" | "some";

/** What a reader does with the entity boxes: one part's box, or the master box over all parts. */
export type EntityPartsEvent = { readonly kind: "part"; readonly part: string } | { readonly kind: "master"; readonly parts: readonly string[] };

/** The master box's state over `parts` (#265: "one that ticks all"). */
export function entityPartsShown(marked: EntityParts, parts: readonly string[]): EntityPartsShown {
  const on = parts.filter((part) => marked.has(part)).length;
  return on === 0 ? "none" : on === parts.length ? "all" : "some";
}

/**
 * The entity boxes' one transition (#265: "per subentry" and "one that ticks all"): a part's box turns its part on or
 * off; the master box turns every part off when all are on, else every part on.
 */
export function nextEntityParts(marked: EntityParts, event: EntityPartsEvent): EntityParts {
  if (event.kind === "part") {
    const next = new Set(marked);
    if (!next.delete(event.part)) next.add(event.part);
    return next;
  }
  return entityPartsShown(marked, event.parts) === "all" ? NONE : new Set(event.parts);
}

const NONE: EntityParts = new Set();
const PINNED_KEY = "dmw.regest.textPinned";

/**
 * The text pinned while one reads its cards (#261, Q1 A): pinned by default; unpinned and pinned again by the reader,
 * remembered per person in the browser as the level is. Only the unpinned state is stored.
 */
function usePinnedText(): readonly [boolean, (pinned: boolean) => void] {
  const pinned = useStoredString(PINNED_KEY) !== "off";
  const choose = useCallback((next: boolean) => { setStoredString(PINNED_KEY, next ? null : "off"); }, []);
  return [pinned, choose] as const;
}

/** The regest view's one reading state: its level, the parts whose entities are marked, and whether the text is pinned. */
export function useRegestReadability() {
  const [level, onLevel] = useDetailLevel();
  const [pinned, onPinned] = usePinnedText();
  const [entityParts, onEntityParts] = useReducer(nextEntityParts, NONE);
  return { level, onLevel, pinned, onPinned, entityParts, onEntityParts };
}
