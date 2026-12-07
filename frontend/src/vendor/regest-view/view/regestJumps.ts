import { useCallback, useState, type RefObject } from "react";
import type { RegestActions } from "../actions";

/**
 * What the reader has chosen on the view and the jumps they make (#266, #267). `selected`: the chosen lines' keys;
 * `shownEntity`: the entity a link leads to, whose words are marked for that jump whatever the reader chose to show.
 * Each jump goes through the page's `jump`, so it can be taken back: what was chosen comes back, and the reader lands on
 * the control they jumped from. A landing goes through the page's `land`.
 */
export function useRegestJumps(container: RefObject<HTMLElement | null>, { jump: record, land }: Pick<RegestActions, "jump" | "land">, onTarget: ((key: string | null) => void) | undefined) {
  const [selected, setSelected] = useState<readonly string[] | null>(null);
  const [shownEntity, setShownEntity] = useState<string | null>(null);
  const landOn = useCallback((target: Element | null | undefined, block: ScrollLogicalPosition, takeFocus = false) => {
    if (!(target instanceof HTMLElement)) return;
    if (land === undefined) target.scrollIntoView({ block, behavior: "smooth" });
    else land(target, block, takeFocus);
  }, [land]);
  /** Chooses `lines` (none: lets go), with the entity whose words show for a jump; the address follows. */
  const choose = useCallback((lines: readonly string[] | null, entity: string | null = null) => {
    setSelected(lines);
    setShownEntity(entity);
    onTarget?.(lines?.[0] ?? null);
  }, [onTarget]);
  const jump = useCallback((move: () => void) => {
    if (record === undefined) {
      move();
      return;
    }
    const root = container.current;
    const active = root?.ownerDocument.activeElement;
    const origin = active instanceof HTMLElement && root?.contains(active) === true ? active : null;
    const before = { selected, shownEntity };
    record(move, () => {
      choose(before.selected, before.shownEntity);
      requestAnimationFrame(() => { if (origin?.isConnected === true) landOn(origin, "center", true); });
    });
  }, [record, container, selected, shownEntity, choose, landOn]);
  return { selected, setSelected, shownEntity, choose, jump, landOn };
}
