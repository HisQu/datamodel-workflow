import React from "react";
import MenuIcon from "@mui/icons-material/Menu";
import { ArrowLeftIcon, ArrowRightIcon } from "@heroicons/react/24/outline";
import LanguageThemeControls from "../ui/LanguageThemeControls";
import TopbarControl from "../ui/TopbarControl";
import { classNames } from "../ui/classNames";
import BranchSelector from "../../ontologyBranch/BranchSelector";
import { Link } from "react-router-dom";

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
  t,
}: DrawerTopBarProps) {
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
        <BranchSelector label={t("app.branch")} createLabel={t("ontologyBranch.createAction")} />
        <div className="text-sm">
          {t("app.pageInfo", {
            currentPage,
            totalPages,
            count,
          })}
        </div>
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
      <TopbarControl as="externalLink" to="http://mephisto.inf-ki.uni-jena.de:8080" className="mr-2">
        {t("app.toInception")}
      </TopbarControl>
      <TopbarControl as="internalLink" to="/app/profile" className="mr-2">
        {t("app.profile")}
      </TopbarControl>
    </header>
  );
}
