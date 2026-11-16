import type { CSSProperties, ReactNode } from "react";
import { createPortal } from "react-dom";
import { classNames } from "../styles/classNames";

/** The room a tooltip keeps from the window's bottom edge, in pixels. */
const WINDOW_MARGIN = 8;

/**
 * Below the anchor, growing away from the nearer window edge, and never past the window's
 * bottom: a longer text scrolls inside it.
 */
function tooltipPosition(anchor: DOMRect): CSSProperties {
  const top = anchor.bottom;
  const maxHeight = Math.max(window.innerHeight - top - WINDOW_MARGIN, 0);
  return anchor.left < window.innerWidth / 2
    ? { top, left: anchor.left, maxHeight }
    : { top, right: window.innerWidth - anchor.right, maxHeight };
}

/**
 * A tooltip under an element, shown while it or its anchor is hovered, or the anchor is
 * focused (`useAnchoredTooltip`).
 * It lives in a portal, so sidebars and scrolling panes don't clip it. It is visual only:
 * the element carries the same text for screen readers, by `aria-describedby` or its name.
 */
export default function AnchoredTooltip({ anchor, className, children }: { anchor: Element; className?: string; children: ReactNode }) {
  return createPortal(
    <span aria-hidden="true" data-tooltip-owner={anchor.getAttribute("data-tooltip-owner")} className={classNames("app-anchored-tooltip", className)} style={tooltipPosition(anchor.getBoundingClientRect())}>
      <span className="app-tooltip">{children}</span>
    </span>,
    document.body,
  );
}
