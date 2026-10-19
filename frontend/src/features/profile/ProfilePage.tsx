import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { requestEmailVerification, type SignedInAccount } from "../../api/accountsApi";
import { appPaths } from "../../app/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import ComingInMilestone from "../../milestones/ComingInMilestone";
import { useSession } from "../../session/sessionContext";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import StatusMessage from "../../ui/feedback/StatusMessage";
import DefinitionListItem from "../../ui/layout/DefinitionListItem";
import IssueReportForm from "./IssueReportForm";

/** The one profile route, inside the app shell (UX-29). */
export default function ProfilePage() {
  const { t } = useTranslation();
  const { session } = useSession();

  return (
    <div className="app-main h-full p-6">
      <div className="app-card w-full max-w-2xl p-6 shadow-sm">
        {session.status === "signedIn" ? (
          <AccountDetails account={session.account} />
        ) : (
          <>
            <h1 className="app-title mb-5 text-xl font-semibold">{t("profile.title")}</h1>
            <ComingInMilestone feature="accounts" />
          </>
        )}
        <IssueReportForm />
      </div>
    </div>
  );
}

function AccountDetails({ account }: { account: SignedInAccount }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { signOut } = useSession();
  const signOutSubmission = useSubmission();
  const verification = useSubmission();

  return (
    <>
      <div className="mb-5 flex items-center justify-between gap-3">
        <h1 className="app-title text-xl font-semibold">{t("profile.title")}</h1>
        <AppButton
          onClick={() => {
            signOutSubmission.submit(async () => {
              await signOut();
              await navigate(appPaths.login());
            });
          }}
          variant="dangerSolid"
          size="sm"
          disabled={signOutSubmission.state.status === "submitting"}
        >
          {t("profile.logout")}
        </AppButton>
      </div>
      {signOutSubmission.state.status === "failed" ? (
        <ErrorNotice error={signOutSubmission.state.error} className="mb-4" />
      ) : null}

      <dl className="app-divide-y">
        <DefinitionListItem term={t("profile.username")}>{account.displayName}</DefinitionListItem>
        <DefinitionListItem term={t("profile.email")}>{account.email}</DefinitionListItem>
        <DefinitionListItem term={t("profile.status")}>
          <span
            className={`app-chip inline-flex px-2 py-0.5 text-xs font-medium ${
              account.emailVerified ? "app-chip-success" : "app-chip-warning"
            }`}
          >
            {account.emailVerified ? t("profile.verified") : t("profile.unverified")}
          </span>
        </DefinitionListItem>
      </dl>

      {account.emailVerified ? null : (
        <div className="mt-4">
          <AppButton
            onClick={() => {
              verification.submit(() => requestEmailVerification(account.email));
            }}
            disabled={verification.state.status === "submitting" || verification.state.status === "succeeded"}
            className="w-full"
            variant="secondary"
          >
            {verification.state.status === "submitting"
              ? t("profile.resendSending")
              : verification.state.status === "succeeded"
                ? t("profile.resendDone")
                : t("profile.resendAction")}
          </AppButton>
          {verification.state.status === "succeeded" ? (
            <StatusMessage tone="success" className="mt-3">{t("profile.resendSent")}</StatusMessage>
          ) : null}
          {verification.state.status === "failed" ? <ErrorNotice error={verification.state.error} className="mt-3" /> : null}
        </div>
      )}
    </>
  );
}
