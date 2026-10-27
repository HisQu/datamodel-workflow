import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";

interface ValueEditorProps {
  label: string;
  /** The input's kinds: a `boolean` is a checkbox, an `integer` or `number` a number field, anything else text. */
  kinds: readonly string[];
  value: unknown;
  disabled?: boolean;
  onChange: (value: string | number | boolean) => void;
}

/** One value for a step input. The server checks it against the input's kinds (ADR-0032 D7); this only picks the control. */
export default function ValueEditor({ label, kinds, value, disabled = false, onChange }: ValueEditorProps) {
  if (kinds.includes("boolean")) {
    return <input type="checkbox" aria-label={label} checked={value === true} disabled={disabled} onChange={(event) => { onChange(event.target.checked); }} />;
  }
  const numeric = kinds.includes("integer") || kinds.includes("number");
  return (
    <input
      aria-label={label}
      className={`${FORM_COMPACT_CONTROL_CLASS} w-48`}
      type={numeric ? "number" : "text"}
      disabled={disabled}
      value={value === null || value === undefined ? "" : typeof value === "string" || typeof value === "number" ? value : JSON.stringify(value)}
      onChange={(event) => { onChange(numeric && event.target.value !== "" ? Number(event.target.value) : event.target.value); }}
    />
  );
}
