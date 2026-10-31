import React, { useId, type ReactNode } from "react";
import AnchoredTooltip from "../overlays/AnchoredTooltip";
import { useAnchoredTooltip } from "../overlays/useAnchoredTooltip";
import { buttonClassName, type ButtonSize, type ButtonVariant } from "../styles/buttonStyles";
import { classNames } from "../styles/classNames";

interface AppButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
  /**
   * Why the action can't be taken here and now (P-B, F107). The button stays visible and
   * focusable, looks unavailable, does nothing when pressed, and says why on hover and on
   * focus, and to screen readers through `aria-describedby`.
   */
  unavailable?: ReactNode;
}

export default function AppButton({
  variant = "secondary",
  size = "md",
  fullWidth = false,
  className,
  type = "button",
  unavailable,
  ...props
}: AppButtonProps) {
  const look = classNames(buttonClassName(variant, size), fullWidth && "w-full", className);
  if (unavailable !== undefined && unavailable !== null && unavailable !== false) {
    return <UnavailableButton type={type} className={look} reason={unavailable} {...props} />;
  }
  return <button type={type} className={look} {...props} />;
}

/** An unavailable action with its reason, through the shared anchored tooltip (`useAnchoredTooltip`). */
// A caller's `disabled` is dropped too: natively disabled, it couldn't take focus to say why (W-22, Sol r1 S2).
function UnavailableButton({ reason, onClick: _ignored, disabled: _focusable, "aria-describedby": describedBy, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { reason: ReactNode }) {
  const reasonId = useId();
  const tooltip = useAnchoredTooltip();
  return (
    <>
      <button
        {...props}
        aria-disabled="true"
        // A press does nothing, a form's submit included.
        onClick={(event) => { event.preventDefault(); }}
        aria-describedby={describedBy === undefined ? reasonId : `${describedBy} ${reasonId}`}
        {...tooltip.hoverProps()}
        {...tooltip.focusProps()}
      />
      <span id={reasonId} className="sr-only">{reason}</span>
      {tooltip.shown === null ? null : <AnchoredTooltip anchor={tooltip.shown.anchor}>{reason}</AnchoredTooltip>}
    </>
  );
}
