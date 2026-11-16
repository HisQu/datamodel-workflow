import type { CSSProperties, ReactNode } from "react";
import { createPortal } from "react-dom";
import { classNames } from "../styles/classNames";

/** The room a tooltip keeps from the window's edge, in pixels. */
const WINDOW_MARGIN = 8;
/** Below this room under its anchor, about four lines, a tooltip goes above if there is more room there. */
const ENOUGH_ROOM = 80;

type TooltipSide = "below" | "above";

/**
 * Below the anchor, or above it where the room below is short and the room above larger, so
 * an anchor at the window's bottom still shows its text. It grows away from the nearer side
 * edge and never past the window: a longer text scrolls inside it.
 */
function tooltipPlacement(anchor: DOMRect): { side: TooltipSide; style: CSSProperties } {
  const roomBelow = Math.max(window.innerHeight - anchor.bottom - WINDOW_MARGIN, 0);
  const roomAbove = Math.max(anchor.top - WINDOW_MARGIN, 0);
  const side: TooltipSide = roomBelow < ENOUGH_ROOM && roomAbove > roomBelow ? "above" : "below";
  const vertical = side === "below"
    ? { top: anchor.bottom, maxHeight: roomBelow }
    : { bottom: window.innerHeight - anchor.top, maxHeight: roomAbove };
  const horizontal = anchor.left < window.innerWidth / 2
    ? { left: anchor.left }
    : { right: window.innerWidth - anchor.right };
  return { side, style: { ...vertical, ...horizontal } };
}

/**
 * A tooltip at an element, shown while it or its anchor is hovered, or the anchor is
 * focused (`useAnchoredTooltip`).
 * It lives in a portal, so sidebars and scrolling panes don't clip it. It is visual only:
 * the element carries the same text for screen readers, by `aria-describedby` or its name.
 */
export default function AnchoredTooltip({ anchor, className, children }: { anchor: Element; className?: string; children: ReactNode }) {
  const { side, style } = tooltipPlacement(anchor.getBoundingClientRect());
  return createPortal(
    <span aria-hidden="true" data-tooltip-owner={anchor.getAttribute("data-tooltip-owner")} data-side={side} className={classNames("app-anchored-tooltip", className)} style={style}>
      <span className="app-tooltip">{children}</span>
    </span>,
    document.body,
  );
}
