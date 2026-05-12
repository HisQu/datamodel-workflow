import React from "react";
import {
  FORM_CONTROL_CLASS,
  FORM_HELP_TEXT_CLASS,
  FORM_LABEL_WITH_SPACING_CLASS,
} from "./formStyles";

interface OntologyUserInputFieldProps {
  id?: string;
  label: string;
  required?: boolean;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  placeholder?: string;
  hint?: string;
  rows?: number;
}

export default function OntologyUserInputField({
  id,
  label,
  required = false,
  value,
  onChange,
  disabled = false,
  placeholder,
  hint,
  rows = 6,
}: OntologyUserInputFieldProps) {
  return (
    <div>
      <label htmlFor={id} className={FORM_LABEL_WITH_SPACING_CLASS}>
        {label}{" "}
        {required ? <span style={{ color: "var(--app-danger)" }}>*</span> : null}
      </label>
      <textarea
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={disabled}
        placeholder={placeholder}
        rows={rows}
        className={FORM_CONTROL_CLASS}
      />
      {hint ? <p className={FORM_HELP_TEXT_CLASS}>{hint}</p> : null}
    </div>
  );
}
