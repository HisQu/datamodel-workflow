import type { ReactNode } from "react";
import { FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../styles/formStyles";
import { classNames } from "../styles/classNames";

interface FieldGroupProps {
  /** Names the group: read before each of its options. */
  legend: ReactNode;
  /** Reads the legend to screen readers only, where the group's place already names it on screen. */
  legendHidden?: boolean;
  hint?: ReactNode;
  disabled?: boolean;
  /** Layout of the options (gap, columns); the legend looks like every field label. */
  className?: string;
  children: ReactNode;
}

/** A group of options or fields under one name, such as radio buttons for one choice. */
export default function FieldGroup({ legend, legendHidden = false, hint, disabled, className, children }: FieldGroupProps) {
  return (
    <fieldset className={classNames("space-y-1 text-sm", className)} disabled={disabled}>
      <legend className={legendHidden ? "sr-only" : FORM_LABEL_WITH_SPACING_CLASS}>{legend}</legend>
      {hint === undefined ? null : <p className={FORM_HELP_TEXT_CLASS}>{hint}</p>}
      {children}
    </fieldset>
  );
}
