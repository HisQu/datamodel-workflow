import { useTranslation } from "react-i18next";
import { NavLink, Outlet } from "react-router";
import { appPaths } from "../../app/appPaths";
import { classNames } from "../../ui/styles/classNames";

const PROFILE_PAGES = [
  { path: appPaths.profile(), labelKey: "profile.pages.account", end: true },
  { path: appPaths.profileConnectors(), labelKey: "profile.pages.connectors", end: false },
] as const;

/** The profile area (UX-29: one route each): the account, and the user's connectors. */
export default function ProfileLayout() {
  const { t } = useTranslation();

  return (
    <div className="app-main h-full space-y-5 p-6">
      <nav aria-label={t("profile.pages.label")} className="flex gap-2">
        {PROFILE_PAGES.map((page) => (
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
      </nav>
      <Outlet />
    </div>
  );
}
