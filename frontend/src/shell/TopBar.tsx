import { ArrowsRightLeftIcon, Bars3Icon, ViewColumnsIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { NavLink } from "react-router";
import { appPaths } from "../shared/routing/appPaths";
import { useSession } from "../session/sessionContext";
import { sessionPermits } from "../session/sessionMachine";
import ConnectionIndicator from "../serverStatus/ConnectionIndicator";
import ReviewInboxBadge from "../features/reviews/inbox/ReviewInboxBadge";
import HostOfferBadge from "../features/threads/hosting/HostOfferBadge";
import HelpMenu from "../features/help/HelpMenu";
import ProjectMenu from "../projects/menu/ProjectMenu";
import TopbarControl from "../ui/buttons/TopbarControl";
import LanguageThemeControls from "../ui/controls/LanguageThemeControls";
import { classNames } from "../ui/styles/classNames";
import { APP_SECTIONS } from "./appSections";
import { SIDEBAR_WIDTH_CLASS } from "./sidebarLayout";
import type { SplitView } from "./splitView/useSplitView";

interface TopBarProps {
  /** The split view's side page has the sections only: it follows the main page's project, language and theme. */
  variant: "main" | "side";
  sidebarOpen: boolean;
  /** `null` on pages without a sidebar. */
  onOpenSidebar: (() => void) | null;
  /** The split view's controls; `null` in the side page and on narrow screens (web-app.md WA-2). */
  split: SplitView | null;
}

export default function TopBar({ variant, sidebarOpen, onOpenSidebar, split }: TopBarProps) {
  const { t } = useTranslation();
  const main = variant === "main";
  const { session } = useSession();
  const mayAdminister = sessionPermits(session, "manage_installation");
  const splitOpen = split?.sidePath != null;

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
      {main ? (
        <>
          <h1 className="ml-3 text-xl font-semibold">{t("app.title")}</h1>
          <ProjectMenu className="ml-3" />
        </>
      ) : null}

      <nav
        className={classNames("flex min-w-0 items-center overflow-x-auto", main ? "ml-auto mr-2" : "mx-3")}
        aria-label={t("shell.sectionsNavigation")}
      >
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
              {section.id === "reviews" && main ? <ReviewInboxBadge /> : null}
            </NavLink>
          ))}
        </div>
      </nav>

      {split === null ? null : (
        <div className="mr-1 flex items-center gap-1">
          <TopbarControl
            className={classNames("px-2", splitOpen && "app-topbar-nav-button-active")}
            aria-pressed={splitOpen}
            aria-label={t("shell.split.toggle")}
            title={t(splitOpen ? "shell.split.close" : "shell.split.open")}
            onClick={splitOpen ? split.close : split.open}
          >
            <ViewColumnsIcon className="h-4 w-4" aria-hidden="true" />
          </TopbarControl>
          {splitOpen ? (
            <TopbarControl className="px-2" aria-label={t("shell.split.swap")} title={t("shell.split.swap")} onClick={split.swap}>
              <ArrowsRightLeftIcon className="h-4 w-4" aria-hidden="true" />
            </TopbarControl>
          ) : null}
        </div>
      )}
      {main ? (
        <>
          <ConnectionIndicator className="mr-1" />
          <LanguageThemeControls
            className="mr-1"
            compact={true}
            showLabels={false}
            showSymbols={true}
            slim={true}
            layout="inline"
            variant="topbar"
          />
          {mayAdminister ? (
            <TopbarControl as="link" to={appPaths.administrationAccounts()} className="mr-1">
              {t("administration.title")}
            </TopbarControl>
          ) : null}
          <TopbarControl as="link" to={appPaths.profile()} className="mr-1">
            {t("app.profile")}
          </TopbarControl>
          <HelpMenu className="mr-2" />
        </>
      ) : null}
    </header>
  );
}
