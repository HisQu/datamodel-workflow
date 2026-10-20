import React from "react";
import { classNames } from "../styles/classNames";

type TooltipWidth = "sm" | "md" | "lg";

interface HoverTooltipProps {
  tooltip: React.ReactNode;
  width?: TooltipWidth;
  className?: string;
  tooltipClassName?: string;
  children: React.ReactNode;
}

const WIDTH_CLASS: Record<TooltipWidth, string> = {
  sm: "app-hover-tooltip-sm",
  md: "app-hover-tooltip-md",
  lg: "app-hover-tooltip-lg",
};

export default function HoverTooltip({
  tooltip,
  width = "md",
  className,
  tooltipClassName,
  children,
}: HoverTooltipProps) {
  return (
    <span className={classNames("app-hover-tooltip-anchor", className)}>
      {children}
      <span
        role="tooltip"
        className={classNames("app-tooltip app-hover-tooltip", WIDTH_CLASS[width], tooltipClassName)}
      >
        {tooltip}
      </span>
    </span>
  );
}
