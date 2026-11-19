import { useTranslation } from "react-i18next";
import type { TypeLineage } from "../../../api/content/typeLineage";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import { typesHint } from "../../workflows/inputCards/typeWords";
import TextArea from "../../../ui/forms/TextArea";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { valueControlOf } from "./valueControl";

interface ValueEditorProps {
  label: string;
  /** The input's data types: they pick the control (`valueControlOf`). */
  accepts: readonly DataTypeRef[];
  /** Each accepted type's lineage from module B: a project's subtype of `xsd:integer` takes the whole-number field. */
  lineages?: readonly TypeLineage[];
  value: unknown;
  disabled?: boolean;
  onChange: (value: string | number | boolean) => void;
}

/**
 * One value for a step input. The server checks it against the input's types (ADR-0032 D7);
 * this only picks the control, each type's own or its nearest ancestor's (D8), and hints
 * the types in plain words on hover and, in an empty field, on focus (V23). Text starts on one
 * line and grows with what is typed, so a short code stays short and a research question is
 * read back whole (IM-THREAD, Inputs, 19 Nov).
 */
export default function ValueEditor({ label, accepts, lineages = [], value, disabled = false, onChange }: ValueEditorProps) {
  const { t } = useTranslation();
  const control = valueControlOf(accepts, lineages);
  const hint = typesHint(accepts, t) ?? undefined;
  if (control === "checkbox") {
    return <input type="checkbox" aria-label={label} title={hint} checked={value === true} disabled={disabled} onChange={(event) => { onChange(event.target.checked); }} />;
  }
  const shown = value === null || value === undefined ? "" : typeof value === "string" || typeof value === "number" ? value : JSON.stringify(value);
  if (control === "text" || control === "line") {
    return (
      <TextArea aria-label={label} className={FORM_COMPACT_CONTROL_CLASS} rows={1} singleLine={control === "line"} title={hint} placeholder={hint}
        disabled={disabled} value={shown} onChange={(event) => { onChange(event.target.value); }} />
    );
  }
  return (
    <input
      aria-label={label}
      className={`${FORM_COMPACT_CONTROL_CLASS} w-48`}
      type="number"
      // A decimal takes any fraction; the browser's default step of 1 would refuse 0.5.
      step={control === "number" ? "any" : 1}
      title={hint}
      placeholder={hint}
      disabled={disabled}
      value={shown}
      onChange={(event) => { onChange(event.target.value !== "" ? Number(event.target.value) : event.target.value); }}
    />
  );
}
