import { coreTypeName, type DataTypeRef } from "../../../api/content/workflowsApi";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";

interface ValueEditorProps {
  label: string;
  /** The input's data types: a `Boolean` is a checkbox, an `Integer` or `Number` a number field, anything else text. */
  accepts: readonly DataTypeRef[];
  value: unknown;
  disabled?: boolean;
  onChange: (value: string | number | boolean) => void;
}

/** One value for a step input. The server checks it against the input's types (ADR-0032 D7); this only picks the control. */
export default function ValueEditor({ label, accepts, value, disabled = false, onChange }: ValueEditorProps) {
  const names = accepts.filter((reference) => !reference.many).map(coreTypeName);
  if (names.includes("Boolean")) {
    return <input type="checkbox" aria-label={label} checked={value === true} disabled={disabled} onChange={(event) => { onChange(event.target.checked); }} />;
  }
  const numeric = names.includes("Integer") || names.includes("Number");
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
