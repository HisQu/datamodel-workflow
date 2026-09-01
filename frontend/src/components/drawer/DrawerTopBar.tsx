import React from "react";
import MenuIcon from "@mui/icons-material/Menu";
import { ArrowLeftIcon, ArrowRightIcon } from "@heroicons/react/24/outline";
import LanguageThemeControls from "../ui/LanguageThemeControls";
import TopbarControl from "../ui/TopbarControl";
import { classNames } from "../ui/classNames";
import BranchSelector from "../../ontologyBranch/BranchSelector";

interface DrawerTopBarProps {
  open: boolean;
  currentPage: number;
  totalPages: number;
  count: number;
  hasPreviousRegest: boolean;
  hasNextRegest: boolean;
  onSelectPreviousRegest: () => void;
  onSelectNextRegest: () => void;
  onOpenDrawer: () => void;
  appView: "regest" | "ontology";
  onAppViewChange?: (nextView: "regest" | "ontology") => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function DrawerTopBar({
  open,
  currentPage,
  totalPages,
  count,
  hasPreviousRegest,
  hasNextRegest,
  onSelectPreviousRegest,
  onSelectNextRegest,
  onOpenDrawer,
  appView,
  onAppViewChange,
  t,
}: DrawerTopBarProps) {
  const renderViewButton = (view: "regest" | "ontology", label: string) => {
    const active = appView === view;
    return (
      <button
        type="button"
        className={classNames(
          "rounded px-2.5 py-1 text-sm font-medium transition sm:px-3",
          active ? "" : "app-action-link"
        )}
        style={
          active
            ? { background: "var(--app-accent-soft)", color: "var(--app-text)" }
            : undefined
        }
        onClick={() => onAppViewChange?.(view)}
        aria-pressed={active}
      >
        {label}
      </button>
    );
  };

  return (
    <header
      className={`
        fixed top-0 z-50
        flex h-16 items-center
        app-topbar
        transition-all duration-300 ease-in-out
        right-0 ${open ? "left-[200px]" : "left-0"}
      `}
    >
      <button
        onClick={onOpenDrawer}
        className={classNames(
          "app-topbar-action ml-4 p-2",
          "focus:outline-none focus:ring-2 focus:ring-white",
          open ? "hidden" : "block"
        )}
        aria-label={t("drawer.openAria")}
      >
        <MenuIcon className="h-6 w-6" />
      </button>
      <h1 className="ml-4 text-xl font-semibold">{t("app.title")}</h1>
      <div className="ml-auto mr-4 flex items-center gap-2">
        <div
          className="flex items-center gap-1 rounded p-1"
          style={{
            border: "var(--app-border-width) solid var(--app-border)",
            background: "var(--app-surface-muted)",
          }}
        >
          {renderViewButton("regest", t("app.regestView"))}
          {renderViewButton("ontology", t("app.ontologyView"))}
        </div>

        <BranchSelector
          label={t("app.branch")}
          createLabel={t("ontologyBranch.createAction")}
          importLabel={t("ontologyBranch.importAction")}
        />
        
        {appView === "regest" ? (
          <>
            <TopbarControl
              type="button"
              onClick={onSelectPreviousRegest}
              disabled={!hasPreviousRegest}
              aria-label={t("app.previous")}
            >
              <ArrowLeftIcon className="h-4 w-4" />
              <span>{t("app.previous")}</span>
            </TopbarControl>
            <TopbarControl
              type="button"
              onClick={onSelectNextRegest}
              disabled={!hasNextRegest}
              aria-label={t("app.next")}
            >
              <span>{t("app.next")}</span>
              <ArrowRightIcon className="h-4 w-4" />
            </TopbarControl>
          </>
        ) : null}
      </div>
      <LanguageThemeControls
        className="mr-2"
        compact={true}
        showLabels={false}
        showSymbols={true}
        slim={true}
        layout="inline"
        variant="topbar"
      />
      <TopbarControl as="link" to="/app/profile" className="mr-2">
        {t("app.profile")}
      </TopbarControl>
    </header>
  );
}
