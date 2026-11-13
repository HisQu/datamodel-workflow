import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  ArrowLeftIcon,
  MagnifyingGlassIcon,
} from "@heroicons/react/20/solid";
import { XMarkIcon } from "@heroicons/react/24/outline";
import AppButton from "../ui/AppButton";
import IconButton from "../ui/IconButton";
import LoadingIndicator from "../ui/LoadingIndicator";
import {
  FORM_CONTROL_CLASS,
  FORM_LABEL_CLASS,
  FORM_SELECT_CLASS,
} from "../ui/formStyles";
import { HoverTooltip } from "../ui";
import {
  FulltextScoringOption,
  RegestTypeFilter,
} from "../../types/regestTypes";
import { useAuth } from "../../auth/AuthContext";
import { apiUrl } from "../../config/api";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../../ontologyBranch/branchUrls";

interface AnnotationTypesResponse {
  success: boolean;
  header_entities: string[];
  subentry_entities: string[];
}

interface ExpertSearchProps {
  activeType: RegestTypeFilter;
  onTypeFilterChange: (type: RegestTypeFilter) => void;
  activeSortBy: "id" | "created_at" | "version";
  onSortByChange: (sortBy: "id" | "created_at" | "version") => void;
  scoringOption: FulltextScoringOption;
  onScoringOptionChange: (option: FulltextScoringOption) => void;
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
  searchQuery: string;
  onSearchQueryChange: (value: string) => void;
  searchLoading: boolean;
  onSearchSubmit: (event: React.FormEvent) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function ExpertSearch({
  activeType,
  onTypeFilterChange,
  activeSortBy,
  onSortByChange,
  scoringOption,
  onScoringOptionChange,
  useShortRegestIds,
  onToggleShortRegestIds,
  searchOntologyBoxes,
  onToggleSearchOntologyBoxes,
  headerAnnotationLabels,
  onHeaderAnnotationLabelsChange,
  subentryAnnotationLabels,
  onSubentryAnnotationLabelsChange,
  searchQuery,
  onSearchQueryChange,
  searchLoading,
  onSearchSubmit,
  t,
}: ExpertSearchProps) {
  const [open, setOpen] = useState(false);
  const [searchHelpOpen, setSearchHelpOpen] = useState(false);
  const [annotationTypes, setAnnotationTypes] =
    useState<AnnotationTypesResponse | null>(null);
  const [annotationTypesLoading, setAnnotationTypesLoading] = useState(false);
  const [annotationTypesError, setAnnotationTypesError] = useState<
    string | null
  >(null);
  const searchFormRef = useRef<HTMLFormElement>(null);
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();

  const handleSearchSubmit = (event: React.FormEvent) => {
    const hasAnnotationLabels =
      headerAnnotationLabels.length > 0 || subentryAnnotationLabels.length > 0;
    if (
      (searchQuery.trim() || (hasAnnotationLabels && !searchOntologyBoxes)) &&
      !searchLoading
    ) {
      setOpen(false);
      setSearchHelpOpen(false);
    }
    onSearchSubmit(event);
  };

  const renderSearchForm = (autoFocus = false) => (
    <form ref={searchFormRef} onSubmit={handleSearchSubmit} className="relative">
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
          title={t("drawer.tooltipSearchInput")}
          placeholder={
            useShortRegestIds
              ? t("drawer.searchPlaceholderShort")
              : t("drawer.searchPlaceholderFull")
          }
          className={`${FORM_CONTROL_CLASS} pl-9 pr-9`}
          disabled={searchLoading}
          autoFocus={autoFocus}
        />
        {searchLoading ? (
          <LoadingIndicator
            label=""
            className="absolute right-2 top-1/2 -translate-y-1/2 py-0 [&>span]:hidden"
          />
        ) : null}
      </div>
    </form>
  );

  useEffect(() => {
    if (!open) return;

    let cancelled = false;
    const loadAnnotationTypes = async () => {
      setAnnotationTypesLoading(true);
      setAnnotationTypesError(null);
      try {
        const response = await fetchJSON<AnnotationTypesResponse>(
          apiUrl(
            withBranchQuery("/api/regests/annotation-types", activeBranch)
          )
        );
        if (!response?.success) {
          throw new Error(t("drawer.annotationLabelsLoadFailed"));
        }
        if (!cancelled) {
          setAnnotationTypes(response);
        }
      } catch (error) {
        if (!cancelled) {
          setAnnotationTypesError(
            error instanceof Error
              ? error.message
              : t("drawer.annotationLabelsLoadFailed")
          );
        }
      } finally {
        if (!cancelled) {
          setAnnotationTypesLoading(false);
        }
      }
    };

    void loadAnnotationTypes();
    return () => {
      cancelled = true;
    };
  }, [activeBranch, fetchJSON, open, t]);

  useEffect(() => {
    if (!open) return;

    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        setSearchHelpOpen(false);
      }
    };

    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [open]);

  return (
    <>
      {!open ? <div className="mb-2">{renderSearchForm()}</div> : null}
      <AppButton
        type="button"
        onClick={() =>
          setOpen((previous) => {
            if (previous) setSearchHelpOpen(false);
            return !previous;
          })
        }
        title={t("drawer.tooltipToggleExpertSearch")}
        aria-expanded={open}
        aria-controls="expert-search-options"
        fullWidth={true}
        variant="secondary"
        size="sm"
      >
        {t("drawer.expertSearch")}
      </AppButton>
      {open &&
        createPortal(
          <div
            id="expert-search-options"
            role="group"
            aria-label={
              searchHelpOpen
                ? t("drawer.searchHelp.title")
                : t("drawer.expertSearch")
            }
            className="app-expert-search-popover app-dropdown-panel"
          >
            <div className="app-dropdown-panel-content space-y-3">
              <div className="app-dropdown-panel-title flex items-center justify-between">
                <h2 className="text-base font-semibold">
                  {searchHelpOpen
                    ? t("drawer.searchHelp.title")
                    : t("drawer.expertSearch")}
                </h2>
                <div className="flex items-center gap-2">
                  <IconButton
                    label={
                      searchHelpOpen
                        ? t("drawer.expertSearch")
                        : t("drawer.searchHelp.button")
                    }
                    title={
                      searchHelpOpen
                        ? t("drawer.expertSearch")
                        : t("drawer.searchHelp.buttonTitle")
                    }
                    onClick={() => setSearchHelpOpen((previous) => !previous)}
                    className="p-1"
                  >
                    {searchHelpOpen ? (
                      <ArrowLeftIcon className="h-5 w-5" />
                    ) : (
                      <MagnifyingGlassIcon className="h-5 w-5" />
                    )}
                  </IconButton>
                  <IconButton
                    label={t("common.close")}
                    title={t("drawer.tooltipCloseExpertSearch")}
                    onClick={() => {
                      setOpen(false);
                      setSearchHelpOpen(false);
                    }}
                    className="p-1"
                  >
                    <XMarkIcon className="h-5 w-5" />
                  </IconButton>
                </div>
              </div>
              {searchHelpOpen ? (
                <div className="space-y-4">
                  <p className="app-text-muted">
                    {t("drawer.searchHelp.subtitle")}
                  </p>
                  <section>
                    <h3 className="mb-1 text-sm font-semibold">
                      {t("drawer.searchHelp.queryTitle")}
                    </h3>
                    <p className="app-text-muted">
                      {t("drawer.searchHelp.queryDescription")}
                    </p>
                    <p className="mt-2 app-text-muted">
                      {t("drawer.searchHelp.querySyntax")}
                    </p>
                    <p className="mt-2 app-text-muted">
                      {t("drawer.searchHelp.queryDirectives")}
                    </p>
                    <p className="mt-2 app-text-muted">
                      {t("drawer.searchHelp.fuzzySyntax")}
                    </p>
                  </section>
                  <section>
                    <h3 className="mb-1 text-sm font-semibold">
                      {t("drawer.searchHelp.scopeTitle")}
                    </h3>
                    <p className="app-text-muted">
                      {t("drawer.searchHelp.scopeDescription")}
                    </p>
                  </section>
                  <section>
                    <h3 className="mb-1 text-sm font-semibold">
                      {t("drawer.searchHelp.filtersTitle")}
                    </h3>
                    <p className="app-text-muted">
                      {t("drawer.searchHelp.filtersDescription")}
                    </p>
                  </section>
                  <section>
                    <h3 className="mb-1 text-sm font-semibold">
                      {t("drawer.searchHelp.scoringTitle")}
                    </h3>
                    <p className="app-text-muted">
                      {t("drawer.searchHelp.scoringConstant")}
                    </p>
                    <p className="mt-2 app-text-muted">
                      {t("drawer.searchHelp.scoringBm25")}
                    </p>
                  </section>
                  <section>
                    <h3 className="mb-1 text-sm font-semibold">
                      {t("drawer.searchHelp.resultsTitle")}
                    </h3>
                    <p className="app-text-muted">
                      {t("drawer.searchHelp.resultsDescription")}
                    </p>
                  </section>
                </div>
              ) : (
                <>
                  {renderSearchForm(true)}
                  <div>
                    <label className={FORM_LABEL_CLASS}>
                      {t("filter.regestType")}
                    </label>
                    <select
                      value={activeType}
                      title={t("drawer.tooltipFilterRegestType")}
                      onChange={(event) =>
                        onTypeFilterChange(event.target.value as RegestTypeFilter)
                      }
                      className={`mt-2 ${FORM_SELECT_CLASS}`}
                    >
                      <option value="all">{t("filter.type.all")}</option>
                      <option value="raw">{t("filter.type.raw")}</option>
                      <option value="annotated">{t("filter.type.annotated")}</option>
                      <option value="ontology">{t("filter.type.ontology")}</option>
                    </select>
                  </div>
                  { // The Sort Option is disabled because it serves no porpuse with fulltext search
                  /* <div>
                    <label className={FORM_LABEL_CLASS}>
                      {t("filter.sortBy")}
                    </label>
                    <select
                      value={activeSortBy}
                      title={t("drawer.tooltipSortRegests")}
                      onChange={(event) =>
                        onSortByChange(
                          event.target.value as "id" | "created_at" | "version"
                        )
                      }
                      className={`mt-2 ${FORM_SELECT_CLASS}`}
                    >
                      <option value="id">{t("filter.sort.id")}</option>
                      <option value="created_at">
                        {t("filter.sort.created_at")}
                      </option>
                      <option value="version">{t("filter.sort.version")}</option>
                    </select>
                  </div> */}
                  <div>
                    <label className={FORM_LABEL_CLASS}>
                      {t("drawer.scoringOption")}
                    </label>
                    <select
                      value={scoringOption}
                      title={t("drawer.tooltipScoringOption")}
                      onChange={(event) =>
                        onScoringOptionChange(
                          event.target.value as FulltextScoringOption
                        )
                      }
                      className={`mt-2 ${FORM_SELECT_CLASS}`}
                    >
                      <option value="constant">Constant</option>
                      <option value="Bm_25">Bm 25</option>
                    </select>
                  </div>
                  <label
                    className="flex cursor-pointer items-center gap-2"
                    title={t("drawer.tooltipShortIdFormat")}
                  >
                    <input
                      type="checkbox"
                      checked={useShortRegestIds}
                      onChange={(event) =>
                        onToggleShortRegestIds(event.target.checked)
                      }
                      className="app-checkbox"
                    />
                    <span className="text-xs app-text-muted">
                      {t("drawer.shortIdFormat")}
                    </span>
                  </label>
                  <label
                    className="flex cursor-pointer items-center gap-2"
                    title={t("drawer.tooltipSearchOntologyBoxes")}
                  >
                    <input
                      type="checkbox"
                      checked={searchOntologyBoxes}
                      onChange={(event) =>
                        onToggleSearchOntologyBoxes(event.target.checked)
                      }
                      className="app-checkbox"
                    />
                    <span className="text-xs app-text-muted">
                      {t("drawer.searchOntologyBoxes")}
                    </span>
                  </label>
                  <section
                    aria-label={t("drawer.annotationLabels")}
                    className="grid grid-cols-2 gap-3"
                  >
                    {(
                      [
                        {
                          title: t("drawer.headerEntityLabels"),
                          labels: annotationTypes?.header_entities ?? [],
                          selected: headerAnnotationLabels,
                          setSelected: onHeaderAnnotationLabelsChange,
                        },
                        {
                          title: t("drawer.subentryEntityLabels"),
                          labels: annotationTypes?.subentry_entities ?? [],
                          selected: subentryAnnotationLabels,
                          setSelected: onSubentryAnnotationLabelsChange,
                        },
                      ] as const
                    ).map(({ title, labels, selected, setSelected }) => (
                      <div key={title} className="min-w-0">
                        <h3 className={FORM_LABEL_CLASS}>{title}</h3>
                        <details className="relative mt-2">
                          <summary
                            title={t("drawer.tooltipSelectAnnotationLabels")}
                            className={`${FORM_SELECT_CLASS} flex cursor-pointer list-none items-center justify-between gap-2`}
                          >
                            <span className="truncate">
                              {selected.length
                                ? t("drawer.annotationLabelsSelected", {
                                  count: selected.length,
                                })
                                : t("drawer.selectAnnotationLabels")}
                            </span>
                            <span aria-hidden="true">▾</span>
                          </summary>
                          <div className="app-dropdown-panel mt-1 max-h-48 w-full overflow-y-auto p-2">
                            {annotationTypesLoading ? (
                              <p className="app-dropdown-panel-text">
                                {t("common.loading")}
                              </p>
                            ) : annotationTypesError ? (
                              <p role="alert" className="app-dropdown-panel-text">
                                {annotationTypesError}
                              </p>
                            ) : labels.length ? (
                              labels.map((label) => (
                                <label
                                  key={label}
                                  className="flex cursor-pointer items-center gap-2 py-1 text-xs"
                                  title={t("drawer.tooltipToggleAnnotationLabel")}
                                >
                                  <input
                                    type="checkbox"
                                    checked={selected.includes(label)}
                                    onChange={(event) =>
                                      setSelected((current) =>
                                        event.target.checked
                                          ? [...current, label]
                                          : current.filter(
                                            (item) => item !== label
                                          )
                                      )
                                    }
                                    className="app-checkbox"
                                  />
                                  <span className="break-words app-text-muted">
                                    {label}
                                  </span>
                                </label>
                              ))
                            ) : (
                              <p className="app-dropdown-panel-text">
                                {t("drawer.noAnnotationLabels")}
                              </p>
                            )}
                          </div>
                        </details>
                      </div>
                    ))}
                  </section>
                  <div className="flex gap-2">
                    <AppButton
                      type="button"
                      onClick={() => {
                        onTypeFilterChange("all");
                        onHeaderAnnotationLabelsChange([]);
                        onSubentryAnnotationLabelsChange([]);
                      }}
                      className="flex-1"
                      variant="secondary"
                      size="sm"
                    >
                      {t("drawer.clearFilters")}
                    </AppButton>
                    <AppButton
                      type="button"
                      onClick={() => searchFormRef.current?.requestSubmit()}
                      disabled={searchLoading}
                      className="flex-1"
                      variant="primary"
                      size="sm"
                    >
                      {t("drawer.search")}
                    </AppButton>
                  </div>
                </>
              )}
            </div>
          </div>,
          document.body
        )}
    </>
  );
}
