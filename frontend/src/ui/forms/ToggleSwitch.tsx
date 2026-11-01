interface ToggleSwitchProps {
  checked: boolean;
  /** The switch's name for screen readers, unless `labelledBy` names the element that says it. */
  label?: string;
  labelledBy?: string;
  describedBy?: string;
  disabled?: boolean;
  onChange: (checked: boolean) => void;
}

/**
 * An on/off switch for something that applies at once, such as a group's permission
 * (WAI-ARIA APG "Switch"): a button with `role="switch"`; Space and Enter flip it.
 */
export default function ToggleSwitch({ checked, label, labelledBy, describedBy, disabled = false, onChange }: ToggleSwitchProps) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={labelledBy === undefined ? label : undefined}
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      disabled={disabled}
      className="app-switch"
      onClick={() => {
        onChange(!checked);
      }}
    />
  );
}
