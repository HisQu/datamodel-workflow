import { useTranslation } from "react-i18next";
import { useEffect, useRef } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import type { SignedInAccount } from "../../api/accountsApi";
import { appPaths, PROFILE_PREFERENCES_ANCHOR } from "../../shared/routing/appPaths";
import PersonAvatar from "../../ui/avatars/PersonAvatar";
import LanguageThemeControls from "../../ui/controls/LanguageThemeControls";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSession } from "../../session/sessionContext";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import DefinitionListItem from "../../ui/layout/DefinitionListItem";
import SignUpNotifications from "./SignUpNotifications";
import SidebarLayoutPreferences from "./preferences/SidebarLayoutPreferences";
import HelpViewPreferences from "./HelpViewPreferences";
import ThreadViewPreferences from "./ThreadViewPreferences";
import MemoryPreferences from "./MemoryPreferences";
import WorkflowViewPreferences from "./WorkflowViewPreferences";
import Chip from "../../ui/feedback/Chip";
import AvatarSettings from "./avatar/AvatarSettings";
import ExternalConnections from "./connections/ExternalConnections";

/**
 * `/profile`: the account, then Personal preferences (F14, option A, PM-8): language,
 * theme and the view defaults, which the account menu opens at `#preferences`.
 */
export default function ProfilePage() {
  const { t } = useTranslation();
  const { session } = useSession();
  const { hash } = useLocation();
  const preferencesRef = useRef<HTMLElement>(null);
  useEffect(() => {
    if (hash === `#${PROFILE_PREFERENCES_ANCHOR}`) preferencesRef.current?.scrollIntoView({ block: "start" });
  }, [hash]);

  return (
    <div className="app-card w-full max-w-2xl p-6 shadow-sm">
      {session.status === "signedIn" ? <AccountDetails account={session.session.account} /> : null}
      {session.status === "signedIn" ? <ExternalConnections /> : null}
      <section ref={preferencesRef} id={PROFILE_PREFERENCES_ANCHOR} aria-labelledby="profile-preferences-title" className="mt-8 scroll-mt-20 border-t pt-6">
        <h2 id="profile-preferences-title" className="app-title text-lg font-semibold">{t("profile.preferences.title")}</h2>
        <LanguageThemeControls className="mt-3" />
        <SidebarLayoutPreferences />
        <ThreadViewPreferences />
        <WorkflowViewPreferences />
        <MemoryPreferences />
        <HelpViewPreferences />
      </section>
    </div>
  );
}

function AccountDetails({ account }: { account: SignedInAccount }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { signOut } = useSession();
  const signOutSubmission = useSubmission();

  return (
    <>
      <div className="mb-5 flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <PersonAvatar userId={account.userId} name={account.displayName} size="lg" />
          <h1 className="app-title text-xl font-semibold">{t("profile.title")}</h1>
        </div>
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

      <p className="app-text-muted mb-4 text-sm">
        {t("profile.personalPermissions")}{" "}
        <Link to={appPaths.profileConnectors()} className="app-link underline">{t("profile.pages.connectors")}</Link>
      </p>
      <dl className="app-divide-y">
        <DefinitionListItem term={t("profile.avatar.title")}>
          <AvatarSettings account={account} />
        </DefinitionListItem>
        <DefinitionListItem term={t("profile.displayName")}>{account.displayName}</DefinitionListItem>
        <DefinitionListItem term={t("profile.email")}>{account.email}</DefinitionListItem>
        <DefinitionListItem term={t("profile.accountRole")}>
          <Chip className="font-medium">
            {t(`profile.accountRoles.${account.accountRole}`)}
          </Chip>
        </DefinitionListItem>
      </dl>
      {account.accountRole === "administrator" ? <SignUpNotifications /> : null}
    </>
  );
}
