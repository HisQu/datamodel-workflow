import { ChevronDownIcon } from "@heroicons/react/20/solid";
import type { TFunction } from "i18next";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { OPEN_DOMAIN, type ValueDomain } from "../../../api/content/stepPlans";
import type { TypePresentation } from "../../../api/content/typePresentations";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import { spaced, typesHint } from "../../workflows";
import TextArea from "../../../ui/forms/TextArea";
import { FORM_COMPACT_CONTROL_CLASS, FORM_ERROR_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { typedNumber, valueControlOf } from "./valueControl";

interface ValueEditorProps {
  label: string;
  /** The input's data types: they pick the control (`valueControlOf`). */
  accepts: readonly DataTypeRef[];
  /** How module B enters each accepted type: a project's subtype of `xsd:integer` takes the whole-number field. */
  presentations?: readonly TypePresentation[];
  /** What its tool parameter declares: the values to pick from, or a number's bounds (#230). */
  domain?: ValueDomain;
  value: unknown;
  disabled?: boolean;
  /** `null` where a number field holds text it can't take: the plan refuses it, so nothing runs with it. */
  onChange: (value: string | number | boolean | null) => void;
}

/**
 * One value for a step input. The server checks it against the input's types (ADR-0032 D7);
 * this only picks the control, each type's own or its nearest ancestor's (D8), and hints
 * the types in plain words on hover and, in an empty field, on focus (V23). Text starts on one
 * line and grows with what is typed, so a short code stays short and a research question is
 * read back whole (IM-THREAD, Inputs, 19 Nov). What a tool parameter declares decides first
 * (#230): its values are picked, never typed, and a number shows its bounds; a structured
 * value is never typed as text.
 */
export default function ValueEditor({
  label,
  accepts,
  presentations = [],
  domain = OPEN_DOMAIN,
  value,
  disabled = false,
  onChange,
}: ValueEditorProps) {
  const { t } = useTranslation();
  // Text a number field can't take stays in view, with why, while the value forwarded is `null` (review P2-01).
  const [unread, setUnread] = useState<string | null>(null);
  const control = valueControlOf(accepts, presentations, domain);
  const hint = typesHint(accepts, t) ?? undefined;
  if (control === "none") return <p className="app-text-muted text-xs">{t("threads.current.inputs.notTyped")}</p>;
  if (control === "checkbox") {
    return (
      <input
        type="checkbox"
        aria-label={label}
        title={hint}
        checked={value === true}
        disabled={disabled}
        onChange={(event) => {
          onChange(event.target.checked);
        }}
      />
    );
  }
  if (control === "choice") {
    const picked = typeof value === "string" && domain.choices.includes(value) ? value : "";
    // A choice shows its chevron as the version selector does: the shared select style draws none.
    return (
      <div className="relative max-w-xs">
        <select
          aria-label={label}
          className={FORM_SELECT_CLASS}
          title={hint}
          disabled={disabled}
          value={picked}
          onChange={(event) => {
            onChange(event.target.value);
          }}
        >
          {/* Until one is picked, the field says so; a declared value is never typed (#230). */}
          {picked === "" ? (
            <option value="" disabled={true}>
              {t("threads.current.inputs.choose")}
            </option>
          ) : null}
          {domain.choices.map((choice) => (
            <option key={choice} value={choice}>
              {spaced(choice)}
            </option>
          ))}
        </select>
        <ChevronDownIcon
          aria-hidden="true"
          className="app-text-muted pointer-events-none absolute inset-y-0 right-2 my-auto h-5 w-5"
        />
      </div>
    );
  }
  const shown =
    value === null || value === undefined
      ? ""
      : typeof value === "string" || typeof value === "number"
        ? value
        : JSON.stringify(value);
  if (control === "text" || control === "line") {
    return (
      <TextArea
        aria-label={label}
        className={FORM_COMPACT_CONTROL_CLASS}
        rows={1}
        singleLine={control === "line"}
        title={hint}
        placeholder={hint}
        disabled={disabled}
        value={shown}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
    );
  }
  const limits = limitsText(domain, t);
  const refused = value === null && unread !== null && unread.trim() !== "";
  return (
    <>
      <input
        aria-label={label}
        className={`${FORM_COMPACT_CONTROL_CLASS} w-48`}
        type="number"
        // A decimal takes any fraction; the browser's default step of 1 would refuse 0.5.
        step={control === "number" ? "any" : 1}
        min={domain.minimum ?? undefined}
        max={domain.maximum ?? undefined}
        inputMode={control === "integer" ? "numeric" : "decimal"}
        title={hint}
        placeholder={hint}
        disabled={disabled}
        aria-invalid={refused}
        value={value === null && unread !== null ? unread : shown}
        onChange={(event) => {
          const typed = typedNumber(event.target.value, control);
          setUnread(typed === null ? event.target.value : null);
          onChange(typed);
        }}
      />
      {refused ? (
        <p className={`${FORM_ERROR_TEXT_CLASS} text-xs`}>{t(`threads.current.inputs.notNumber.${control}`)}</p>
      ) : null}
      {limits === null ? null : <p className="app-text-muted text-xs">{limits}</p>}
    </>
  );
}

/** A number's declared bounds in words; `null` where it declares none. */
function limitsText({ minimum, maximum }: ValueDomain, t: TFunction): string | null {
  if (minimum !== null && maximum !== null) return t("threads.current.inputs.limits.between", { minimum, maximum });
  if (minimum !== null) return t("threads.current.inputs.limits.atLeast", { minimum });
  return maximum === null ? null : t("threads.current.inputs.limits.atMost", { maximum });
}
