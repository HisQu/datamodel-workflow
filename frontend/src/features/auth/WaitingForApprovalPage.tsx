import { useTranslation } from "react-i18next";
import AuthCardPage from "./AuthCardPage";
import BackToSignInLink from "./BackToSignInLink";

/** No session or product access is granted while the installation decides. */
export default function WaitingForApprovalPage() {
  const { t } = useTranslation();
  return (
    <AuthCardPage title={t("waitingApproval.title")}>
      <p className="app-text-muted mb-4">{t("waitingApproval.message")}</p>
      <BackToSignInLink />
    </AuthCardPage>
  );
}
