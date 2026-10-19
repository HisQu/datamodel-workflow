import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useSearchParams } from "react-router";
import { confirmEmailVerification } from "../../api/accountsApi";
import { appPaths } from "../../app/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import StatusMessage from "../../ui/feedback/StatusMessage";
import AuthCardPage from "./AuthCardPage";

/** Opened from the link in a verification email: confirms the token once. */
export default function VerifyEmailPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [query] = useSearchParams();
  const token = query.get("token") ?? "";
  const { state, submit } = useSubmission();

  useEffect(() => {
    if (token !== "" && state.status === "idle") {
      submit(() => confirmEmailVerification(token));
    }
  }, [state.status, submit, token]);

  return (
    <AuthCardPage title={t("verify.title")}>
      {token === "" ? <StatusMessage tone="error">{t("verify.noToken")}</StatusMessage> : null}
      {token !== "" && (state.status === "idle" || state.status === "submitting") ? (
        <p className="app-text-muted mb-4">{t("verify.wait")}</p>
      ) : null}
      {state.status === "succeeded" ? <StatusMessage tone="success">{t("verify.success")}</StatusMessage> : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <AppButton variant="primary" className="mt-4" onClick={() => void navigate(appPaths.login())}>
        {t("verify.toApp")}
      </AppButton>
    </AuthCardPage>
  );
}
