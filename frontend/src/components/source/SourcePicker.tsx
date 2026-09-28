import React, { useId, useState } from "react";
import { CorpusRecord } from "../../api/corpusImports";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import SourceSuggestions from "./SourceSuggestions";

interface Props {
  label: string;
  disabled?: boolean;
  excludeIds?: string[];
  onSelect: (record: CorpusRecord) => boolean | void | Promise<boolean | void>;
}

/** Managed-source lookup; selected IDs are still resolved by the server on save. */
export default function SourcePicker({ label, disabled = false, excludeIds = [], onSelect }: Props) {
  const inputId = useId();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  return <SourceSuggestions query={query} open={open} disabled={disabled} excludeIds={excludeIds}
    onOpen={() => setOpen(true)}
    onClose={() => setOpen(false)} onSelect={async record => {
      const selected = await onSelect(record);
      if (selected !== false) setQuery("");
      return selected;
    }}>
    {({ comboboxProps, handleKeyDown }) => <>
      <label htmlFor={inputId}>{label}</label>
      <input id={inputId} className={FORM_CONTROL_CLASS} value={query} maxLength={120} disabled={disabled}
        {...comboboxProps} onFocus={() => setOpen(true)}
        onChange={event => { setQuery(event.target.value); setOpen(true); }}
        onKeyDown={handleKeyDown} />
    </>}
  </SourceSuggestions>;
}
