import { useTranslation } from "react-i18next";
import { Outlet } from "react-router";
import { useSession } from "../../session/sessionContext";
import { sessionPermits } from "../../session/sessionMachine";
import { appPaths } from "../../shared/routing/appPaths";
import StatusMessage from "../../ui/feedback/StatusMessage";
import PageNav from "../../ui/navigation/PageNav";

/**
 * Administration (web-app.md WA-8): what the installation sets, for administrators, as
 * GitHub's and GitLab's admin areas: accounts and inviting to DMW, server keys, the
 * installation's settings with the defaults for new projects, its groups (F18), its
 * ResearchSpace (F5), and the deleted projects (F121).
 */
export default function AdministrationLayout() {
  const { t } = useTranslation();
  const { session } = useSession();
  if (!sessionPermits(session, "manage_installation")) {
    return (
      <div className="p-6">
        <StatusMessage tone="info">{t("administration.onlyAdministrators")}</StatusMessage>
      </div>
    );
  }
  return (
    <div className="app-main h-full space-y-5 p-6">
      <PageNav
        label={t("administration.title")}
        pages={[
          { path: appPaths.administrationAccounts(), label: t("administration.pages.accounts") },
          { path: appPaths.administrationServerKeys(), label: t("administration.pages.serverKeys") },
          { path: appPaths.administrationInstallation(), label: t("administration.pages.installation") },
          { path: appPaths.administrationGroups(), label: t("administration.pages.groups") },
          { path: appPaths.administrationResearchSpace(), label: t("administration.pages.researchSpace") },
          { path: appPaths.administrationDeletedProjects(), label: t("administration.pages.deletedProjects") },
        ]}
      />
      <Outlet />
    </div>
  );
}
