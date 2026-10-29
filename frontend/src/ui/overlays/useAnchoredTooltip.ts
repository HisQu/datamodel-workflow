import { useEffect, useId, useReducer, useState, type FocusEvent, type MouseEvent } from "react";

function isTooltipTarget(target: EventTarget | null, owner: string): boolean {
  return target instanceof Element && target.closest(".app-anchored-tooltip")?.getAttribute("data-tooltip-owner") === owner;
}

export interface ShownTooltip<T> {
  readonly content: T;
  /** The hovered or focused element; the tooltip is placed under it on every render. */
  readonly anchor: Element;
}

/**
 * When an `AnchoredTooltip` shows, and what it says: while its element is hovered or
 * focused, or while the pointer is over its tooltip. Hover wins over focus, and leaving
 * one keeps the other. It follows its element when a pane scrolls or the window resizes,
 * and Escape dismisses it (WCAG 1.4.13). An
 * element a render removes, such as an action that went away, takes its tooltip with it.
 * `content` says which element's text to show, for a tooltip shared by several; one
 * element alone needs none.
 */
export function useAnchoredTooltip<T = void>() {
  const owner = useId();
  const [hovered, setHovered] = useState<ShownTooltip<T> | null>(null);
  const [focused, setFocused] = useState<ShownTooltip<T> | null>(null);
  const [, follow] = useReducer((tick: number) => tick + 1, 0);
  const candidate = hovered ?? focused;
  const shown = candidate?.anchor.isConnected ? candidate : null;
  const open = shown !== null;
  const anchor = shown?.anchor ?? null;

  // A render that removes the element ran the check above while it was still there, and no
  // event says it left; render again once it has, so its tooltip goes with it.
  useEffect(() => {
    if (anchor === null) {
      return;
    }
    const observer = new MutationObserver(() => {
      if (!anchor.isConnected) follow();
    });
    observer.observe(document.body, { childList: true, subtree: true });
    return () => {
      observer.disconnect();
    };
  }, [anchor]);

  useEffect(() => {
    if (!open || anchor === null) {
      return;
    }
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        // This Escape dismissed the tooltip; nothing else acts on it, such as a page's Back (F87).
        event.preventDefault();
        setHovered(null);
        setFocused(null);
      }
    };
    const leaveTooltip = (event: globalThis.MouseEvent) => {
      if (isTooltipTarget(event.target, owner)
        && !isTooltipTarget(event.relatedTarget, owner)
        && !(event.relatedTarget instanceof Node && anchor.contains(event.relatedTarget))) {
        setHovered(null);
      }
    };
    // The tooltip is portalled; its pointer events don't pass through the anchor.
    document.addEventListener("mouseout", leaveTooltip);
    // Capture, so scrolling any pane moves it along, not only the window.
    window.addEventListener("scroll", follow, true);
    window.addEventListener("resize", follow);
    // Capture too, so the tooltip has Escape before window-wide keys do.
    window.addEventListener("keydown", closeOnEscape, true);
    return () => {
      document.removeEventListener("mouseout", leaveTooltip);
      window.removeEventListener("scroll", follow, true);
      window.removeEventListener("resize", follow);
      window.removeEventListener("keydown", closeOnEscape, true);
    };
  }, [open, anchor, owner]);

  return {
    shown,
    hoverProps: (content: T) => ({
      "data-tooltip-owner": owner,
      onMouseEnter: (event: MouseEvent) => { setHovered({ content, anchor: event.currentTarget }); },
      onMouseLeave: (event: MouseEvent) => {
        if (!isTooltipTarget(event.relatedTarget, owner)) setHovered(null);
      },
    }),
    focusProps: (content: T) => ({
      "data-tooltip-owner": owner,
      onFocus: (event: FocusEvent) => { setFocused({ content, anchor: event.currentTarget }); },
      onBlur: () => { setFocused(null); },
    }),
  };
}
