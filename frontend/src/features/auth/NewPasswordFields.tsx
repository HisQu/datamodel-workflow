import { useTranslation } from "react-i18next";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../../ui/styles/formStyles";

interface NewPasswordFieldsProps {
  idPrefix: string;
  password: string;
  confirmation: string;
  onPasswordChange: (password: string) => void;
  onConfirmationChange: (confirmation: string) => void;
}

/** A new password, typed twice. The server checks its length; the app only compares the two. */
export default function NewPasswordFields({
  idPrefix,
  password,
  confirmation,
  onPasswordChange,
  onConfirmationChange,
}: NewPasswordFieldsProps) {
  const { t } = useTranslation();

  return (
    <>
      <label htmlFor={`${idPrefix}-password`} className={FORM_LABEL_CLASS}>{t("newAccount.password")}</label>
      <input
        id={`${idPrefix}-password`}
        type="password"
        className={`mb-1 ${FORM_CONTROL_CLASS}`}
        value={password}
        onChange={(event) => {
          onPasswordChange(event.target.value);
        }}
        autoComplete="new-password"
        required
      />
      <p className="app-text-muted mb-3 text-xs">{t("newAccount.passwordHint")}</p>
      <label htmlFor={`${idPrefix}-confirmation`} className={FORM_LABEL_CLASS}>{t("newAccount.confirmPassword")}</label>
      <input
        id={`${idPrefix}-confirmation`}
        type="password"
        className={`mb-3 ${FORM_CONTROL_CLASS}`}
        value={confirmation}
        onChange={(event) => {
          onConfirmationChange(event.target.value);
        }}
        autoComplete="new-password"
        required
      />
    </>
  );
}
