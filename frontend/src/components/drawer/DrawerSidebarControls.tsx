import React from "react";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import { FunnelIcon, MagnifyingGlassIcon } from "@heroicons/react/20/solid";
import AppButton from "../ui/AppButton";
import IconButton from "../ui/IconButton";
import LoadingIndicator from "../ui/LoadingIndicator";
import {
  FORM_CONTROL_CLASS,
  FORM_ERROR_TEXT_CLASS,
  FORM_SECTION_TITLE_CLASS,
} from "../ui/formStyles";
import { HoverTooltip } from "../ui";
import { RegestTypeFilter } from "../../types/regestTypes";

interface DrawerSidebarControlsProps {
  activeType: RegestTypeFilter;
  randomEnabled: boolean;
  randomLoading: boolean;
  randomError: string | null;
  searchQuery: string;
  searchLoading: boolean;
  searchError: string | null;
  onRandom: () => void;
  useShortRegestIds: boolean;
  onToggleShortRegestIds: (vaule: boolean) => void;
  searchOntologyBoxes: boolean;
  onToggleSearchOntologyBoxes: (value: boolean) => void;
  onCloseDrawer: () => void;
  onOpenBatchDialog: () => void;
  onOpenExportDialog: () => void;
  onOpenFilterDialog: () => void;
  onSearchQueryChange: (value: string) => void;
  onSearchSubmit: (event: React.FormEvent) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function DrawerSidebarControls({
  activeType,
  randomEnabled,
  randomLoading,
  randomError,
  searchQuery,
  searchLoading,
  searchError,
  onRandom,
  useShortRegestIds,
  onToggleShortRegestIds,
  searchOntologyBoxes,
  onToggleSearchOntologyBoxes,
  onCloseDrawer,
  onOpenBatchDialog,
  onOpenExportDialog,
  onOpenFilterDialog,
  onSearchQueryChange,
  onSearchSubmit,
  t,
}: DrawerSidebarControlsProps) {
  return (
    <>
      <div className="flex h-16 items-center justify-between border-b px-3 app-surface">
        <AppButton
          onClick={onRandom}
          disabled={!randomEnabled || randomLoading}
          variant="secondary"
          size="xs"
          className="font-semibold"
          title={t("drawer.randomTitle")}
        >
          {randomLoading ? t("common.loading") : t("drawer.random")}
        </AppButton>
        <IconButton onClick={onCloseDrawer}>
          <ChevronLeftIcon className="h-6 w-6" />
        </IconButton>
      </div>

      <div className="border-b px-2 py-3 app-surface">
        <p className={`${FORM_SECTION_TITLE_CLASS} mb-2 px-2 text-[11px]`}>
          {t("drawer.processActions")}
        </p>
        <AppButton
          onClick={onOpenBatchDialog}
          fullWidth={true}
          variant="primary"
          className="font-semibold"
        >
          {t("drawer.batch")}
        </AppButton>
        <AppButton
          onClick={onOpenExportDialog}
          fullWidth={true}
          variant="secondary"
          className="mt-2 font-semibold"
        >
          {t("drawer.export")}
        </AppButton>
      </div>

      <div className="mb-4 px-4 pt-4">
        <p className={`${FORM_SECTION_TITLE_CLASS} mb-2 text-[11px]`}>
          {t("drawer.navigation")}
        </p>

        <AppButton
          onClick={onOpenFilterDialog}
          fullWidth={true}
          variant="secondary"
          className="mb-2 inline-flex items-center justify-center gap-2"
        >
          <FunnelIcon className="h-4 w-4" />
          {t("drawer.filter")} {activeType === "all" ? "(alle)" : activeType === "annotated" ? "(ann.)" : `(${activeType})`}
        </AppButton>

        <form onSubmit={onSearchSubmit} className="relative">
          <div className="relative">
            <div className="absolute left-3 top-1/2 -translate-y-1/2">
              <HoverTooltip width="md" tooltip={t("drawer.searchInputFormatHint")}>
                <MagnifyingGlassIcon className="h-4 w-4 app-text-muted" />
              </HoverTooltip>
            </div>

            <input
              type="text"
              value={searchQuery}
              onChange={(event) => onSearchQueryChange(event.target.value)}
              placeholder={
                useShortRegestIds
                  ? t("drawer.searchPlaceholderShort")
                  : t("drawer.searchPlaceholderFull")
              }
              className={`${FORM_CONTROL_CLASS} pl-9 pr-3`}
              disabled={searchLoading}
            />
            {searchLoading ? <LoadingIndicator label="" className="absolute right-2 top-1/2 -translate-y-1/2 py-0 [&>span]:hidden" /> : null}
          </div>
        </form>
        <div className="mt-2 px-2">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={useShortRegestIds}
              onChange={(e) => onToggleShortRegestIds(e.target.checked)}
              className="app-checkbox"
            />
            <span className="text-xs app-text-muted">
              {t("drawer.shortIdFormat")}
            </span>
          </label>
        </div>
        <div className="mt-2 px-2">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={searchOntologyBoxes}
              onChange={(e) => onToggleSearchOntologyBoxes(e.target.checked)}
              className="app-checkbox"
            />
            <span className="text-xs app-text-muted">
              {t("drawer.searchOntologyBoxes")}
            </span>
          </label>
        </div>
        {searchError ? <p className={FORM_ERROR_TEXT_CLASS}>{searchError}</p> : null}
        {randomError ? <p className={FORM_ERROR_TEXT_CLASS}>{randomError}</p> : null}
      </div>
    </>
  );
}
