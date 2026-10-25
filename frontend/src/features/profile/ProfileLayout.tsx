import { useTranslation } from "react-i18next";
import { NavLink, Outlet } from "react-router";
import { appPaths } from "../../shared/routing/appPaths";
import { useSession } from "../../session/sessionContext";
import { classNames } from "../../ui/styles/classNames";
import GuideLink from "../guide/GuideLink";

const PROFILE_PAGES = [
  { path: appPaths.profile(), labelKey: "profile.pages.account", end: true, administratorsOnly: false },
  { path: appPaths.profileConnectors(), labelKey: "profile.pages.connectors", end: false, administratorsOnly: false },
  { path: appPaths.profileMemories(), labelKey: "profile.pages.memories", end: false, administratorsOnly: false },
  { path: appPaths.profileAccounts(), labelKey: "profile.pages.accounts", end: false, administratorsOnly: true },
  { path: appPaths.profileServerKeys(), labelKey: "profile.pages.serverKeys", end: false, administratorsOnly: true },
] as const;

/**
 * The profile area (UX-29: one route each): the account, the user's connectors and
 * personal memories, and for
 * administrators the registrations waiting for approval and the server's API keys.
 */
export default function ProfileLayout() {
  const { t } = useTranslation();
  const { session } = useSession();
  const isAdministrator = session.status === "signedIn" && session.session.account.accountRole === "administrator";

  return (
    <div className="app-main h-full space-y-5 p-6">
      <nav aria-label={t("profile.pages.label")} className="flex gap-2">
        {PROFILE_PAGES.filter((page) => isAdministrator || !page.administratorsOnly).map((page) => (
          <NavLink
            key={page.path}
            to={page.path}
            end={page.end}
            className={({ isActive }) =>
              classNames("app-nav-item px-3 py-1.5 text-sm font-semibold", isActive && "app-nav-item-active")
            }
          >
            {t(page.labelKey)}
          </NavLink>
        ))}
        <GuideLink className="app-nav-item ml-auto px-3 py-1.5 text-sm font-semibold" />
      </nav>
      <Outlet />
    </div>
  );
}
