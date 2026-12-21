import { useTranslation } from "react-i18next";
import { useLocation } from "react-router";
import { ACCOUNT_WAITS, type AccountWait } from "../../api/accountsApi";
import AuthCardPage from "./AuthCardPage";
import BackToSignInLink from "./BackToSignInLink";
import EmailLinkRequest from "./EmailLinkRequest";

/** What the sign-in that led here said: what the account waits for (F133) and the address typed
 * there; none when opened directly. */
function signInReportOf(state: unknown): { wait: AccountWait | null; email: string | undefined } {
  if (typeof state !== "object" || state === null) return { wait: null, email: undefined };
  const waitsFor = "waitsFor" in state ? state.waitsFor : null;
  const email = "email" in state && typeof state.email === "string" ? state.email : undefined;
  return { wait: ACCOUNT_WAITS.find((wait) => wait === waitsFor) ?? null, email };
}

/** No session or product access is granted while the account waits; the page says for what, and
 * where it waits for a confirmed address, sends a new link (#335). */
export default function WaitingForApprovalPage() {
  const { t } = useTranslation();
  const { wait, email } = signInReportOf(useLocation().state);
  return (
    <AuthCardPage title={t("waitingApproval.title")}>
      <p className="app-text-muted mb-4">
        {wait === null ? t("waitingApproval.message") : t(`waitingApproval.waitsFor.${wait}`)}
      </p>
      {wait === "confirm_email" || wait === "confirm_email_then_approval" ? (
        <EmailLinkRequest purpose="verification" email={email} />
      ) : null}
      <BackToSignInLink />
    </AuthCardPage>
  );
}
