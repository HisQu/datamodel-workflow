import { useTranslation } from "react-i18next";
import AuthCardPage from "./AuthCardPage";
import BackToSignInLink from "./BackToSignInLink";
import EmailLinkRequest from "./EmailLinkRequest";

/** `/forgot`: ask for a password reset link (Q-36). The answer is the same for every email. */
export default function ForgotPasswordPage() {
  const { t } = useTranslation();
  return (
    <AuthCardPage title={t("forgot.title")}>
      <EmailLinkRequest purpose="passwordReset" />
      <BackToSignInLink />
    </AuthCardPage>
  );
}
