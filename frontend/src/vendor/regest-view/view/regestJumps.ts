import { useCallback, useEffect, useState, type RefObject } from "react";
import type { RegestActions } from "../actions";

/**
 * What the reader has chosen on the view, and where a jump lands (#266, #267). `selected`: the chosen lines' keys, a
 * statement's or an entity's (`entity:<iri>`). Each choice goes to the page's address (`onTarget`); one the reader
 * jumps to is a step of its own in the page's history, so Back returns to the earlier key. A landing goes through the
 * page's `land`.
 */
export function useRegestJumps(container: RefObject<HTMLElement | null>, { land }: Pick<RegestActions, "land">, onTarget: ((key: string | null, jump: boolean) => void) | undefined) {
  const [selected, setSelected] = useState<readonly string[] | null>(null);
  const landOn = useCallback((target: Element | null | undefined, block: ScrollLogicalPosition, takeFocus = false) => {
    if (!(target instanceof HTMLElement)) return;
    if (land === undefined) target.scrollIntoView({ block, behavior: "smooth" });
    else land(target, block, takeFocus);
  }, [land]);
  /** Chooses `lines` (none: lets go); `jump`: the reader jumped to them. */
  const choose = useCallback((lines: readonly string[] | null, jump = false) => {
    setSelected(lines);
    onTarget?.(lines?.[0] ?? null, jump);
  }, [onTarget]);
  // The other side comes into view, clear of sticky parts (their `scroll-margin`): the card for chosen words, the words
  // for a chosen card. `focusWords`: the card's source control moves focus to the words' mark too.
  const reveal = useCallback((lines: readonly string[], focusWords = false) => {
    requestAnimationFrame(() => {
      const root = container.current;
      landOn(root?.querySelector(`[data-statements~=${JSON.stringify(lines[0] ?? "")}]`), "nearest");
      // The chosen lines' first words, by their keys: a preview still pending highlights other words (Sol review R3, #260).
      const words = lines.length === 0 ? null : root?.querySelector<HTMLElement>(lines.map((key) => `[data-evidence-keys~=${JSON.stringify(key)}]`).join(", "));
      landOn(words, "nearest");
      if (!focusWords) return;
      const bar = lines.map((key) => root?.querySelector<HTMLElement>(`[data-annotation-id^=${JSON.stringify(`evidence:${key}:`)}]`)).find((found) => found != null);
      (bar ?? words)?.focus({ preventScroll: true });
    });
  }, [container, landOn]);
  return { container, selected, setSelected, choose, landOn, reveal };
}

/**
 * Chooses and reveals the lines a shared address names once laid out, and again when the address changes: the
 * warning's links, or Back to an earlier key (#266). `named`: null while there is nothing to name; empty for a key no
 * longer on the page, which leads to its top. Each new target once: letting go clears the address, and a choice made
 * here writes it, already shown.
 */
export function useAddressedKey(named: readonly string[] | null, { container, selected, setSelected, landOn, reveal }: ReturnType<typeof useRegestJumps>) {
  const targetKey = named?.join(" ") ?? null;
  const [seenTarget, setSeenTarget] = useState<string | null>(null);
  const [arrival, setArrival] = useState<{ readonly keys: readonly string[] } | null>(null);
  if (targetKey !== seenTarget) {
    setSeenTarget(targetKey);
    const shown = named === null ? selected === null : selected !== null && named.length > 0 && named.every((key) => selected.includes(key));
    if (!shown) {
      setSelected(named === null || named.length === 0 ? null : named);
      setArrival(named === null ? null : { keys: named });
    }
  }
  useEffect(() => {
    if (arrival === null) return;
    if (arrival.keys.length > 0) reveal(arrival.keys);
    else requestAnimationFrame(() => { landOn(container.current, "start"); });
  }, [arrival, container, reveal, landOn]);
}
