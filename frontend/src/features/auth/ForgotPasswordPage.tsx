import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { requestPasswordReset } from "../../api/accountsApi";
import { appPaths } from "../../app/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../../ui/styles/formStyles";
import AuthCardPage from "./AuthCardPage";

export default function ForgotPasswordPage() {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const { state, submit } = useSubmission();

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(() => requestPasswordReset(email));
  };

  return (
    <AuthCardPage title={t("forgot.title")}>
      <form onSubmit={handleSubmit}>
        <label htmlFor="forgot-email" className={FORM_LABEL_CLASS}>{t("forgot.email")}</label>
        <input
          id="forgot-email"
          type="email"
          className={`mb-3 ${FORM_CONTROL_CLASS}`}
          value={email}
          onChange={(event) => {
            setEmail(event.target.value);
          }}
          autoComplete="email"
          required
        />
        <AppButton type="submit" disabled={state.status === "submitting"} className="w-full" variant="primary">
          {state.status === "submitting" ? t("login.pleaseWait") : t("forgot.requestLink")}
        </AppButton>
        {state.status === "succeeded" ? (
          <StatusMessage tone="success" className="mt-3">{t("forgot.sent")}</StatusMessage>
        ) : null}
        {state.status === "failed" ? <ErrorNotice error={state.error} className="mt-3" /> : null}
        <Link to={appPaths.login()} className="app-link mt-4 inline-block text-sm underline">
          {t("forgot.back")}
        </Link>
      </form>
    </AuthCardPage>
  );
}
