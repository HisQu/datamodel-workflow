import React, { useLayoutEffect, useRef } from "react";
import { classNames } from "../styles/classNames";

type DropdownAlign = "left" | "right";
type DropdownWidth = "sm" | "md" | "lg" | "full";
/** Which side of its anchor the popover opens. */
type DropdownSide = "below" | "above";

/** The room a popover keeps from the window's edge, in pixels (as `AnchoredTooltip`'s). */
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

/** How far a popover at `bounds` moves sideways to stay inside a window `width` wide: none if it fits where it opened. */
function shiftIntoWindow(bounds: Pick<DOMRect, "left" | "right">, width: number): number {
  if (bounds.left < WINDOW_MARGIN) return WINDOW_MARGIN - bounds.left;
  if (bounds.right > width - WINDOW_MARGIN) return Math.max(width - WINDOW_MARGIN - bounds.right, WINDOW_MARGIN - bounds.left);
  return 0;
}

/**
 * A menu or panel under (or above) its anchor, aligned to the anchor's edge. On a narrow window
 * it moves sideways so that none of it runs off the screen (3 Dec, 360 px: a locked button's
 * panel showed only its last line).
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
    if (element === null) return;
    element.style.translate = "";
    const shift = shiftIntoWindow(element.getBoundingClientRect(), document.documentElement.clientWidth);
    if (shift !== 0) element.style.translate = `${shift}px 0`;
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
        className
      )}
    >
      <div className="app-dropdown-panel">{children}</div>
    </div>
  );
}
