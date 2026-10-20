import { Bars3Icon, Squares2X2Icon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { NavLink } from "react-router";
import { appPaths } from "../app/appPaths";
import ConnectionIndicator from "../connection/ConnectionIndicator";
import HostOfferBadge from "../features/threads/hosting/HostOfferBadge";
import ProjectPicker from "../projects/ProjectPicker";
import TopbarControl from "../ui/buttons/TopbarControl";
import LanguageThemeControls from "../ui/controls/LanguageThemeControls";
import { classNames } from "../ui/styles/classNames";
import { APP_SECTIONS } from "./appSections";
import { SIDEBAR_WIDTH_CLASS } from "./sidebarLayout";

interface TopBarProps {
  sidebarOpen: boolean;
  /** `null` on pages without a sidebar. */
  onOpenSidebar: (() => void) | null;
}

export default function TopBar({ sidebarOpen, onOpenSidebar }: TopBarProps) {
  const { t } = useTranslation();

  return (
    <header
      className={classNames(
        "app-topbar fixed right-0 top-0 z-50 flex h-16 items-center transition-all duration-300 ease-in-out",
        sidebarOpen ? SIDEBAR_WIDTH_CLASS.topBarOffset : "left-0",
      )}
    >
      {sidebarOpen || onOpenSidebar === null ? null : (
        <button
          type="button"
          onClick={onOpenSidebar}
          className="app-topbar-action ml-4 p-2 focus:outline-none focus:ring-2 focus:ring-white"
          aria-label={t("shell.openSidebar")}
        >
          <Bars3Icon className="h-6 w-6" />
        </button>
      )}
      <h1 className="ml-4 text-xl font-semibold">{t("app.title")}</h1>
      <ProjectPicker className="ml-4" />
      <TopbarControl as="link" to={appPaths.projects()} className="ml-1 px-2" aria-label={t("projects.manage")} title={t("projects.manage")}>
        <Squares2X2Icon className="h-4 w-4" aria-hidden="true" />
      </TopbarControl>

      <nav className="ml-auto mr-4 flex items-center" aria-label={t("shell.sectionsNavigation")}>
        <div className="app-topbar-view-switch">
          {APP_SECTIONS.map((section) => (
            <NavLink
              key={section.id}
              to={section.path}
              className={({ isActive }) =>
                classNames(
                  "app-topbar-nav-button app-topbar-view-button",
                  isActive && "app-topbar-nav-button-active",
                )
              }
            >
              {t(section.labelKey)}
              {section.id === "threads" ? <HostOfferBadge /> : null}
            </NavLink>
          ))}
        </div>
      </nav>

      <ConnectionIndicator className="mr-2" />
      <LanguageThemeControls
        className="mr-2"
        compact={true}
        showLabels={false}
        showSymbols={true}
        slim={true}
        layout="inline"
        variant="topbar"
      />
      <TopbarControl as="link" to={appPaths.profile()} className="mr-2">
        {t("app.profile")}
      </TopbarControl>
    </header>
  );
}
