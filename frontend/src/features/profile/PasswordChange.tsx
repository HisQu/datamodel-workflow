import { useState } from "react";
import { useTranslation } from "react-i18next";
import { changeOwnPassword } from "../../api/accountsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { isProblemWithCode, lockMinutesOf } from "../../errors/uiError";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import StatusMessage from "../../ui/feedback/StatusMessage";
import Field from "../../ui/forms/Field";
import { FORM_CONTROL_CLASS } from "../../ui/styles/formStyles";
import { NewPasswordFields } from "../auth";

/**
 * One's own password, changed on the Account page (F82, #338, PRV-174): the current one, the
 * new one typed twice, and before Save what the change does to the other sessions and PCs.
 * The server checks the current one as a sign-in does; this session stays signed in.
 */
export default function PasswordChange() {
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [changed, setChanged] = useState(false);
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [mismatch, setMismatch] = useState(false);
  const { state, submit, reset } = useSubmission();
  // No typed password stays in the page once the form closes, whether saved or cancelled.
  const close = (saved: boolean) => {
    setCurrent("");
    setPassword("");
    setConfirmation("");
    setMismatch(false);
    setChanged(saved);
    setEditing(false);
  };
  const open = () => {
    reset();
    setChanged(false);
    setEditing(true);
  };
  const lockMinutes = state.status === "failed" ? lockMinutesOf(state.error) : null;
  if (!editing) {
    return (
      <div className="space-y-2">
        {changed ? <StatusMessage tone="success">{t("reset.successTitle")}</StatusMessage> : null}
        <AppButton type="button" variant="secondary" size="xs" onClick={open}>
          {t("profile.password.change")}
        </AppButton>
      </div>
    );
  }
  const saving = state.status === "submitting";
  return (
    <form
      className="space-y-2"
      onSubmit={(event) => {
        event.preventDefault();
        setMismatch(password !== confirmation);
        if (password !== confirmation) return;
        submit(async () => {
          await changeOwnPassword(current, password);
          close(true);
        });
      }}
    >
      <Field id="own-password-current" label={t("profile.password.current")}>
        {(control) => (
          <input
            {...control}
            type="password"
            className={`mb-3 ${FORM_CONTROL_CLASS}`}
            value={current}
            onChange={(event) => {
              setCurrent(event.target.value);
            }}
            autoComplete="current-password"
            required
          />
        )}
      </Field>
      <NewPasswordFields
        idPrefix="own-password"
        password={password}
        confirmation={confirmation}
        onPasswordChange={setPassword}
        onConfirmationChange={setConfirmation}
      />
      {mismatch ? <StatusMessage tone="error">{t("newAccount.passwordMismatch")}</StatusMessage> : null}
      {state.status === "failed" ? (
        isProblemWithCode(state.error, "invalid_credentials") ? (
          <StatusMessage tone="error">{t("profile.password.wrongCurrent")}</StatusMessage>
        ) : lockMinutes !== null ? (
          <StatusMessage tone="error">{t("profile.password.locked", { count: lockMinutes })}</StatusMessage>
        ) : (
          <ErrorNotice error={state.error} compact />
        )
      ) : null}
      <p className="app-text-muted text-sm">{t("profile.password.effects")}</p>
      <div className="flex flex-wrap gap-2">
        <AppButton type="submit" variant="primary" size="xs" disabled={saving}>
          {t("common.settings.save")}
        </AppButton>
        <AppButton
          type="button"
          variant="secondary"
          size="xs"
          disabled={saving}
          onClick={() => {
            close(false);
          }}
        >
          {t("common.cancel")}
        </AppButton>
      </div>
    </form>
  );
}
