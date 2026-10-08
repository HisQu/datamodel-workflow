import React, { useEffect, useRef, useState } from "react";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";

/** Invalid authored text blocks recipe validation and run preparation. */
export default function JsonField<T>({ label, value, readOnly = false, onChange, onValidityChange }: {
  label: string; value: T; readOnly?: boolean; onChange: (value: T) => void;
  onValidityChange: (field: string, valid: boolean) => void;
}) {
  const serialized = JSON.stringify(value, null, 2);
  const [text, setText] = useState(serialized);
  const [error, setError] = useState("");
  const committed = useRef(serialized);
  useEffect(() => {
    if (committed.current === serialized) return;
    committed.current = serialized; setText(serialized); setError(""); onValidityChange(label, true);
  }, [serialized, label, onValidityChange]);
  useEffect(() => () => onValidityChange(label, true), [label, onValidityChange]);
  return <label className="pipeline-field">{label}<textarea className={FORM_CONTROL_CLASS} value={text} readOnly={readOnly}
    spellCheck={false} onChange={event => {
      setText(event.target.value);
      try {
        const parsed = JSON.parse(event.target.value);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("Enter an object.");
        committed.current = JSON.stringify(parsed, null, 2);
        setError(""); onValidityChange(label, true); onChange(parsed);
      } catch (cause) { setError(cause instanceof Error ? cause.message : "Enter valid JSON."); onValidityChange(label, false); }
    }} />{error && <span className="app-error-text" role="alert">{error}</span>}</label>;
}
