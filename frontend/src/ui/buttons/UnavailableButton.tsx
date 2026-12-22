import React, { useId, type ReactNode } from "react";
import AnchoredTooltip from "../overlays/AnchoredTooltip";
import { useAnchoredTooltip } from "../overlays/useAnchoredTooltip";

/**
 * An action that can't be taken here and now, with why (P-B, F107): it stays in view and focusable, looks
 * unavailable, does nothing when pressed, and says why on hover and on focus through the shared anchored tooltip
 * (`useAnchoredTooltip`), and to screen readers through `aria-describedby`. Any button-like control that is
 * unavailable shows its reason through this one part: AppButton, a segmented control's option, a switch.
 */
// A caller's `disabled` is dropped too: natively disabled, it couldn't take focus to say why (W-22, Sol r1 S2).
export default function UnavailableButton({
  reason,
  reasonClearOf,
  onClick: _ignored,
  disabled: _focusable,
  "aria-describedby": describedBy,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  reason: ReactNode;
  /** A selector for the area around the button, such as its sentences, that the reason's text leaves visible. */
  reasonClearOf?: string | undefined;
}) {
  const reasonId = useId();
  const tooltip = useAnchoredTooltip();
  return (
    <>
      <button
        type="button"
        {...props}
        aria-disabled="true"
        // A press does nothing, a form's submit included.
        onClick={(event) => {
          event.preventDefault();
        }}
        aria-describedby={describedBy === undefined ? reasonId : `${describedBy} ${reasonId}`}
        {...tooltip.hoverProps()}
        {...tooltip.focusProps()}
      />
      <span id={reasonId} className="sr-only">
        {reason}
      </span>
      {tooltip.shown === null ? null : (
        <AnchoredTooltip
          anchor={tooltip.shown.anchor}
          clearOf={reasonClearOf === undefined ? null : tooltip.shown.anchor.closest(reasonClearOf)}
        >
          {reason}
        </AnchoredTooltip>
      )}
    </>
  );
}
