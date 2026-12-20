import React, { useLayoutEffect, useRef } from "react";
import { classNames } from "../styles/classNames";

type DropdownAlign = "left" | "right";
type DropdownWidth = "sm" | "md" | "lg" | "full";
/** Which side of its anchor the popover opens. */
type DropdownSide = "below" | "above";

/** The room a popover keeps from the edge of what it shows in, in pixels (as `AnchoredTooltip`'s from the window's). */
const WINDOW_MARGIN = 8;

interface DropdownPopoverProps {
  open: boolean;
  align?: DropdownAlign;
  width?: DropdownWidth;
  side?: DropdownSide;
  className?: string;
  children: React.ReactNode;
}

const WIDTH_CLASS: Record<DropdownWidth, string> = {
  sm: "app-dropdown-popover-sm",
  md: "app-dropdown-popover-md",
  lg: "app-dropdown-popover-lg",
  full: "app-dropdown-popover-full",
};

interface Span {
  readonly left: number;
  readonly right: number;
}

/** The `overflow-x` values that cut off what reaches past an element's edge. */
const CLIPPING: ReadonlySet<string> = new Set(["hidden", "clip", "auto", "scroll"]);

/** Where the popover can be seen across: the window, narrowed by each ancestor that clips it, such as a sidebar. */
function visibleSpan(element: HTMLElement): Span {
  let span: Span = { left: 0, right: document.documentElement.clientWidth };
  for (let parent = element.parentElement; parent !== null; parent = parent.parentElement) {
    if (!CLIPPING.has(getComputedStyle(parent).overflowX)) continue;
    const bounds = parent.getBoundingClientRect();
    span = { left: Math.max(span.left, bounds.left), right: Math.min(span.right, bounds.right) };
  }
  return { left: span.left + WINDOW_MARGIN, right: span.right - WINDOW_MARGIN };
}

/** How far a popover at `bounds` moves sideways to stay inside `span`: none if it fits where it opened. */
function shiftInto(bounds: Span, span: Span): number {
  if (bounds.left < span.left) return span.left - bounds.left;
  if (bounds.right > span.right) return Math.max(span.right - bounds.right, span.left - bounds.left);
  return 0;
}

/**
 * A menu or panel under (or above) its anchor, aligned to the anchor's edge. On a narrow window
 * or in a sidebar it narrows and moves sideways, so that none of it is cut off (3 Dec, 360 px:
 * a locked button's panel showed only its last line).
 */
export default function DropdownPopover({
  open,
  align = "right",
  width = "md",
  side = "below",
  className,
  children,
}: DropdownPopoverProps) {
  const popover = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const element = popover.current;
    if (element === null) return undefined;
    // Placed again when the window changes size while it is open.
    const place = () => {
      const span = visibleSpan(element);
      element.style.translate = "";
      element.style.maxWidth = `${Math.max(span.right - span.left, 0)}px`;
      const shift = shiftInto(element.getBoundingClientRect(), span);
      if (shift !== 0) element.style.translate = `${shift}px 0`;
    };
    place();
    window.addEventListener("resize", place);
    return () => {
      window.removeEventListener("resize", place);
    };
  });

  if (!open) {
    return null;
  }

  return (
    <div
      ref={popover}
      className={classNames(
        "app-dropdown-popover",
        align === "right" ? "app-dropdown-popover-right" : "app-dropdown-popover-left",
        WIDTH_CLASS[width],
        side === "above" && "app-dropdown-popover-above",
        className,
      )}
    >
      <div className="app-dropdown-panel">{children}</div>
    </div>
  );
}
