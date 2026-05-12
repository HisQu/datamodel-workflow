import React from "react";
import { ChevronDownIcon } from "@heroicons/react/20/solid";
import {
  FORM_ERROR_TEXT_CLASS,
  FORM_HELP_TEXT_CLASS,
  FORM_LABEL_WITH_SPACING_CLASS,
  FORM_SELECT_CLASS,
} from "./formStyles";

export interface VersionOption {
  value: string;
  label: string;
}

interface VersionSelectorProps {
  id: string;
  label: string;
  value: string;
  options: VersionOption[];
  onChange: (nextValue: string) => void;
  placeholder: string;
  disabled?: boolean;
  loadingText?: string;
  errorText?: string | null;
  hintText?: string;
}

export default function VersionSelector({
  id,
  label,
  value,
  options,
  onChange,
  placeholder,
  disabled = false,
  loadingText,
  errorText,
  hintText,
}: VersionSelectorProps) {
  return (
    <div>
      <label htmlFor={id} className={FORM_LABEL_WITH_SPACING_CLASS}>
        {label}
      </label>
      <div className="relative">
        <select
          id={id}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          disabled={disabled}
          className={FORM_SELECT_CLASS}
        >
          <option value="">{placeholder}</option>
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDownIcon
          aria-hidden="true"
          className="app-text-muted pointer-events-none absolute inset-y-0 right-2 my-auto h-5 w-5"
        />
      </div>
      {loadingText ? <p className={FORM_HELP_TEXT_CLASS}>{loadingText}</p> : null}
      {errorText ? <p className={FORM_ERROR_TEXT_CLASS}>{errorText}</p> : null}
      {hintText ? <p className={FORM_HELP_TEXT_CLASS}>{hintText}</p> : null}
    </div>
  );
}
