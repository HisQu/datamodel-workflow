import type { TypeLineage } from "../../../api/content/typeLineage";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import { editViewsOf } from "../../workflows/presentation/resolvePresentation";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";

interface ValueEditorProps {
  label: string;
  /** The input's data types: a `Boolean` is a checkbox, an `Integer` or `Number` a number field, anything else text. */
  accepts: readonly DataTypeRef[];
  /** Each accepted type's lineage from module B: a project's subtype of `Integer` takes the `Integer` field. */
  lineages?: readonly TypeLineage[];
  value: unknown;
  disabled?: boolean;
  onChange: (value: string | number | boolean) => void;
}

/**
 * One value for a step input. The server checks it against the input's types (ADR-0032 D7);
 * this only picks the control, each type's own or its nearest ancestor's (D8).
 */
export default function ValueEditor({ label, accepts, lineages = [], value, disabled = false, onChange }: ValueEditorProps) {
  const views = editViewsOf(accepts, lineages);
  if (views.has("checkbox")) {
    return <input type="checkbox" aria-label={label} checked={value === true} disabled={disabled} onChange={(event) => { onChange(event.target.checked); }} />;
  }
  const numeric = views.has("integer") || views.has("number");
  return (
    <input
      aria-label={label}
      className={`${FORM_COMPACT_CONTROL_CLASS} w-48`}
      type={numeric ? "number" : "text"}
      step={views.has("integer") && !views.has("number") ? 1 : undefined}
      disabled={disabled}
      value={value === null || value === undefined ? "" : typeof value === "string" || typeof value === "number" ? value : JSON.stringify(value)}
      onChange={(event) => { onChange(numeric && event.target.value !== "" ? Number(event.target.value) : event.target.value); }}
    />
  );
}
