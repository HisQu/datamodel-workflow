import type { CSSProperties, ReactNode } from "react";
import { createPortal } from "react-dom";
import { classNames } from "../styles/classNames";

/** The room a tooltip keeps from the window's edge, in pixels. */
const WINDOW_MARGIN = 8;
/** Below this room under its anchor, about four lines, a tooltip goes above if there is more room there. */
const ENOUGH_ROOM = 80;
/** The widest a tooltip grows; a narrow window gives it less (`tooltipPlacement`). */
const MAX_WIDTH = "26rem";

type TooltipSide = "below" | "above";

/** The gap between a tooltip's text and what it keeps clear, in pixels: hover travels through it (`useAnchoredTooltip`). */
const GAP = 4;

/**
 * Below the anchor, or above it where the room below is short and the room above larger, so
 * an anchor at the window's bottom still shows its text. The text keeps clear of `clear`, the
 * area around the anchor it must not cover; the box still starts at the anchor, so the pointer
 * can reach the text. It grows away from the nearer side edge and never past the window: it
 * wraps to the room across, and a longer text scrolls.
 */
function tooltipPlacement(anchor: DOMRect, clear: DOMRect | null): { side: TooltipSide; style: CSSProperties } {
  const top = Math.min(anchor.top, clear?.top ?? anchor.top);
  const bottom = Math.max(anchor.bottom, clear?.bottom ?? anchor.bottom);
  const roomBelow = Math.max(window.innerHeight - bottom - WINDOW_MARGIN, 0);
  const roomAbove = Math.max(top - WINDOW_MARGIN, 0);
  const side: TooltipSide = roomBelow < ENOUGH_ROOM && roomAbove > roomBelow ? "above" : "below";
  const vertical =
    side === "below"
      ? {
          top: anchor.bottom,
          paddingTop: bottom - anchor.bottom + GAP,
          maxHeight: Math.max(window.innerHeight - anchor.bottom - WINDOW_MARGIN, 0),
        }
      : {
          bottom: window.innerHeight - anchor.top,
          paddingBottom: anchor.top - top + GAP,
          maxHeight: Math.max(anchor.top - WINDOW_MARGIN, 0),
        };
  const fromLeft = anchor.left < window.innerWidth / 2;
  const horizontal = fromLeft ? { left: anchor.left } : { right: window.innerWidth - anchor.right };
  const roomAcross = Math.max(
    fromLeft ? window.innerWidth - anchor.left - WINDOW_MARGIN : anchor.right - WINDOW_MARGIN,
    0,
  );
  return { side, style: { ...vertical, ...horizontal, maxWidth: `min(${MAX_WIDTH}, ${roomAcross}px)` } };
}

/**
 * A tooltip at an element, shown while it or its anchor is hovered, or the anchor is
 * focused (`useAnchoredTooltip`); `clearOf` is an area around the anchor its text leaves visible.
 * It lives in a portal, so sidebars and scrolling panes don't clip it. It is visual only:
 * the element carries the same text for screen readers, by `aria-describedby` or its name.
 */
export default function AnchoredTooltip({
  anchor,
  clearOf = null,
  className,
  children,
}: {
  anchor: Element;
  clearOf?: Element | null;
  className?: string;
  children: ReactNode;
}) {
  const { side, style } = tooltipPlacement(anchor.getBoundingClientRect(), clearOf?.getBoundingClientRect() ?? null);
  return createPortal(
    <span
      aria-hidden="true"
      data-tooltip-owner={anchor.getAttribute("data-tooltip-owner")}
      data-side={side}
      className={classNames("app-anchored-tooltip", className)}
      style={style}
    >
      <span className="app-tooltip">{children}</span>
    </span>,
    document.body,
  );
}
