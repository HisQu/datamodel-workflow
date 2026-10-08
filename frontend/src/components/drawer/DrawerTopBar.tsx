import React from "react";
import { useLocation } from "react-router-dom";
import { Bars3Icon } from "@heroicons/react/24/outline";
import LanguageThemeControls from "../ui/LanguageThemeControls";
import TopbarControl from "../ui/TopbarControl";
import { classNames } from "../ui/classNames";
import BranchSelector from "../../ontologyBranch/BranchSelector";
import { useAuth } from "../../auth/AuthContext";
import AccountPortrait from "../auth/AccountPortrait";
import { APP_VIEWS, AppView } from "../../navigation/appViews";
import "./topbar-layout.css";

interface DrawerTopBarProps {
  open: boolean;
  onOpenDrawer: () => void;
  appView: AppView;
  onAppViewChange?: (nextView: AppView) => void;
  showRecordNavigation?: boolean;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function DrawerTopBar({
  open,
  onOpenDrawer,
  appView,
  onAppViewChange,
  showRecordNavigation = true,
  t,
}: DrawerTopBarProps) {
  const location = useLocation();
  const { account } = useAuth();
  const isProfileOpen = location.pathname === "/app/profile";
  const profileTarget = {
    pathname: isProfileOpen ? "/app" : "/app/profile",
    search: location.search,
  };

  return (
    <header
      className={classNames(
        "app-topbar app-topbar-layout fixed top-0 right-0 z-50",
        showRecordNavigation && open ? "left-[200px]" : "left-0"
      )}
    >
      {showRecordNavigation && !open && (
        <button
          type="button"
          onClick={onOpenDrawer}
          className="app-topbar-action app-topbar-menu p-2 focus:outline-none focus:ring-2 focus:ring-white"
          aria-label={t("drawer.openAria")}
        >
          <Bars3Icon className="h-6 w-6" aria-hidden="true" />
        </button>
      )}
      <h1 className="app-topbar-title text-xl font-semibold">{t("app.title")}</h1>
      <div className="app-topbar-navigation">
        <div className="app-topbar-view-switch" role="group" aria-label={t("app.title")}>
          {APP_VIEWS.map(({ view, labelKey }) => (
            <button
              key={view}
              type="button"
              className={classNames(
                "app-topbar-nav-button app-topbar-view-button",
                appView === view && "app-topbar-nav-button-active"
              )}
              onClick={() => onAppViewChange?.(view)}
              aria-pressed={appView === view}
            >
              {t(labelKey)}
            </button>
          ))}
        </div>
        <select
          className="app-topbar-select app-topbar-view-select"
          aria-label={t("app.title")}
          value={appView}
          onChange={event => onAppViewChange?.(event.target.value as AppView)}
        >
          {APP_VIEWS.map(({ view, labelKey }) => <option value={view} key={view}>{t(labelKey)}</option>)}
        </select>
        <BranchSelector
          label={t("app.branch")}
          createLabel={t("ontologyBranch.createAction")}
          importLabel={t("ontologyBranch.importAction")}
        />
      </div>
      <LanguageThemeControls
        className="app-topbar-language-theme"
        compact
        showLabels={false}
        showSymbols
        slim
        layout="inline"
        variant="topbar"
      />
      <TopbarControl as="link" to={profileTarget} className="app-topbar-profile">
        <AccountPortrait src={account?.portrait_data_url ?? null} username={account?.username ?? ""} />
        {t("app.profile")}
      </TopbarControl>
    </header>
  );
}
