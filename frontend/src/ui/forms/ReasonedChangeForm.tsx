import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../buttons/AppButton";
import { FORM_CONTROL_CLASS } from "../styles/formStyles";
import Field from "./Field";

/** The server's limit on a reason for a settings change (accounts `REASON_MAXIMUM_LENGTH`). */
const MAXIMUM_REASON_CHARACTERS = 500;

interface ReasonedChangeFormProps<T> {
  value: T;
  /** Whether the user may change it: then an "Edit" button turns the fields editable. */
  mayChange: boolean;
  /** Draws the fields; without `onChange` they are read-only. */
  children: (value: T, onChange?: (value: T) => void) => ReactNode;
  /** Saves the draft with its reason; the form closes once it succeeds. */
  onSave: (draft: T, reason: string) => Promise<void>;
}

/**
 * Settings that change only with a reason, as the permission history records them
 * (accounts.md ST-1): read-only until "Edit", then the fields, a required reason,
 * and Save or Cancel.
 */
export default function ReasonedChangeForm<T>({ value, mayChange, children, onSave }: ReasonedChangeFormProps<T>) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState<T | null>(null);
  const [reason, setReason] = useState("");
  const { state, submit, reset } = useSubmission();
  const pending = state.status === "submitting";

  if (draft === null) {
    return (
      <div className="space-y-3">
        {children(value)}
        {mayChange ? <AppButton variant="secondary" size="sm" onClick={() => { setDraft(value); }}>{t("common.settings.edit")}</AppButton> : null}
      </div>
    );
  }
  const close = () => {
    setDraft(null);
    setReason("");
    reset();
  };
  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault();
        submit(async () => {
          await onSave(draft, reason.trim());
          close();
        });
      }}
    >
      {children(draft, setDraft)}
      <Field label={t("common.settings.reason")} hint={t("common.settings.reasonHint")}>
        {(control) => (
          <textarea {...control} className={FORM_CONTROL_CLASS} rows={2} maxLength={MAXIMUM_REASON_CHARACTERS} value={reason} required
            onChange={(event) => { setReason(event.target.value); }} />
        )}
      </Field>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <div className="flex gap-2">
        <AppButton type="submit" variant="primary" size="sm" disabled={pending || reason.trim() === ""}>{t("common.settings.save")}</AppButton>
        <AppButton variant="secondary" size="sm" disabled={pending} onClick={close}>{t("common.cancel")}</AppButton>
      </div>
    </form>
  );
}
