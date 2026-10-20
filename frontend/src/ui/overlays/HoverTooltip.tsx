import React from "react";
import { classNames } from "../styles/classNames";

type TooltipWidth = "sm" | "md" | "lg";
/** "right" of the anchor, vertically centred; or "below" it, from its start edge. */
type TooltipPlacement = "right" | "below";

interface HoverTooltipProps {
  tooltip: React.ReactNode;
  /** Lets the anchored control point at the tooltip with `aria-describedby`. */
  id?: string;
  width?: TooltipWidth;
  placement?: TooltipPlacement;
  className?: string;
  tooltipClassName?: string;
  children: React.ReactNode;
}

const WIDTH_CLASS: Record<TooltipWidth, string> = {
  sm: "app-hover-tooltip-sm",
  md: "app-hover-tooltip-md",
  lg: "app-hover-tooltip-lg",
};

const PLACEMENT_CLASS: Record<TooltipPlacement, string> = {
  right: "",
  below: "app-hover-tooltip-below",
};

export default function HoverTooltip({
  tooltip,
  id,
  width = "md",
  placement = "right",
  className,
  tooltipClassName,
  children,
}: HoverTooltipProps) {
  return (
    <span className={classNames("app-hover-tooltip-anchor", className)}>
      {children}
      <span
        id={id}
        role="tooltip"
        className={classNames(
          "app-tooltip app-hover-tooltip",
          WIDTH_CLASS[width],
          PLACEMENT_CLASS[placement],
          tooltipClassName
        )}
      >
        {tooltip}
      </span>
    </span>
  );
}
