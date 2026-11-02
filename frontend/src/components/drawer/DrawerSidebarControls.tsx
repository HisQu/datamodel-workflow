import React from "react";
import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import AppButton from "../ui/AppButton";
import IconButton from "../ui/IconButton";
import ExpertSearch from "./ExpertSearch";
import {
  FORM_ERROR_TEXT_CLASS,
  FORM_SECTION_TITLE_CLASS,
} from "../ui/formStyles";
import {
  FulltextScoringOption,
  RegestTypeFilter,
} from "../../types/regestTypes";

interface DrawerSidebarControlsProps {
  activeType: RegestTypeFilter;
  onTypeFilterChange: (type: RegestTypeFilter) => void;
  activeSortBy: "id" | "created_at" | "version";
  onSortByChange: (sortBy: "id" | "created_at" | "version") => void;
  scoringOption: FulltextScoringOption;
  onScoringOptionChange: (option: FulltextScoringOption) => void;
  randomEnabled: boolean;
  randomLoading: boolean;
  randomError: string | null;
  searchQuery: string;
  searchLoading: boolean;
  searchError: string | null;
  onRandom: () => void;
  useShortRegestIds: boolean;
  onToggleShortRegestIds: (value: boolean) => void;
  searchOntologyBoxes: boolean;
  onToggleSearchOntologyBoxes: (value: boolean) => void;
  headerAnnotationLabels: string[];
  onHeaderAnnotationLabelsChange: React.Dispatch<
    React.SetStateAction<string[]>
  >;
  subentryAnnotationLabels: string[];
  onSubentryAnnotationLabelsChange: React.Dispatch<
    React.SetStateAction<string[]>
  >;
  onCloseDrawer: () => void;
  onOpenBatchDialog: () => void;
  onOpenExportDialog: () => void;
  onSearchQueryChange: (value: string) => void;
  onSearchSubmit: (event: React.FormEvent) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function DrawerSidebarControls({
  activeType,
  onTypeFilterChange,
  activeSortBy,
  onSortByChange,
  scoringOption,
  onScoringOptionChange,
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
  headerAnnotationLabels,
  onHeaderAnnotationLabelsChange,
  subentryAnnotationLabels,
  onSubentryAnnotationLabelsChange,
  onCloseDrawer,
  onOpenBatchDialog,
  onOpenExportDialog,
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

        <div className="mt-2">
          <ExpertSearch
            activeType={activeType}
            onTypeFilterChange={onTypeFilterChange}
            activeSortBy={activeSortBy}
            onSortByChange={onSortByChange}
            scoringOption={scoringOption}
            onScoringOptionChange={onScoringOptionChange}
            useShortRegestIds={useShortRegestIds}
            onToggleShortRegestIds={onToggleShortRegestIds}
            searchOntologyBoxes={searchOntologyBoxes}
            onToggleSearchOntologyBoxes={onToggleSearchOntologyBoxes}
            headerAnnotationLabels={headerAnnotationLabels}
            onHeaderAnnotationLabelsChange={onHeaderAnnotationLabelsChange}
            subentryAnnotationLabels={subentryAnnotationLabels}
            onSubentryAnnotationLabelsChange={onSubentryAnnotationLabelsChange}
            searchQuery={searchQuery}
            onSearchQueryChange={onSearchQueryChange}
            searchLoading={searchLoading}
            onSearchSubmit={onSearchSubmit}
            t={t}
          />
        </div>
        {searchError ? <p className={FORM_ERROR_TEXT_CLASS}>{searchError}</p> : null}
        {randomError ? <p className={FORM_ERROR_TEXT_CLASS}>{randomError}</p> : null}
      </div>
    </>
  );
}
