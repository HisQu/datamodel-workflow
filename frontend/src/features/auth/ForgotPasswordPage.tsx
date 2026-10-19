import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { requestPasswordReset } from "../../api/accountsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import ComingInMilestone from "../../milestones/ComingInMilestone";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../../ui/styles/formStyles";
import AuthCardPage from "./AuthCardPage";
import BackToSignInLink from "./BackToSignInLink";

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
      <ComingInMilestone feature="passwordReset" className="mb-4" />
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
        <BackToSignInLink />
      </form>
    </AuthCardPage>
  );
}
