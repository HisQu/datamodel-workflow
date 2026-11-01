import { useTranslation } from "react-i18next";
import { Outlet, useLocation } from "react-router";
import { useSession } from "../../session/sessionContext";
import { sessionPermits } from "../../session/sessionMachine";
import StatusMessage from "../../ui/feedback/StatusMessage";
import PageNav from "../../ui/navigation/PageNav";
import { ADMINISTRATION_PAGES, administrationPageOf } from "./administrationPages";

/**
 * Administration (web-app.md WA-8): what the installation sets, as GitHub's and GitLab's admin
 * areas: accounts and inviting to DMW, server keys, the installation's settings with the
 * defaults for new projects, its groups, its ResearchSpace (F5), and the deleted projects
 * (F121). Anyone holding one of their installation permissions comes in, and sees the pages
 * that permission opens (accounts.md GS-2).
 */
export default function AdministrationLayout() {
  const { t } = useTranslation();
  const { session } = useSession();
  const { pathname } = useLocation();
  const pages = ADMINISTRATION_PAGES.filter((page) => sessionPermits(session, page.action));
  const current = administrationPageOf(pathname);
  if (pages.length === 0 || (current !== undefined && !pages.includes(current))) {
    return (
      <div className="p-6">
        <StatusMessage tone="info">{t("administration.onlyAdministrators")}</StatusMessage>
      </div>
    );
  }
  return (
    <div className="app-main h-full space-y-5 p-6">
      <PageNav label={t("administration.title")} pages={pages.map((page) => ({ path: page.path, label: t(page.labelKey) }))} />
      {/* The area's widest page, as a project's settings have it; a page may keep to less. */}
      <div className="max-w-6xl">
        <Outlet />
      </div>
    </div>
  );
}
