import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { XMarkIcon } from "@heroicons/react/24/outline";
import AppButton from "../ui/AppButton";
import IconButton from "../ui/IconButton";
import {
  FORM_LABEL_CLASS,
  FORM_SELECT_CLASS,
} from "../ui/formStyles";
import { RegestTypeFilter } from "../../types/regestTypes";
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
  useShortRegestIds: boolean;
  onToggleShortRegestIds: (value: boolean) => void;
  searchOntologyBoxes: boolean;
  onToggleSearchOntologyBoxes: (value: boolean) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function ExpertSearch({
  activeType,
  onTypeFilterChange,
  activeSortBy,
  onSortByChange,
  useShortRegestIds,
  onToggleShortRegestIds,
  searchOntologyBoxes,
  onToggleSearchOntologyBoxes,
  t,
}: ExpertSearchProps) {
  const [open, setOpen] = useState(false);
  const [annotationTypes, setAnnotationTypes] =
    useState<AnnotationTypesResponse | null>(null);
  const [annotationTypesLoading, setAnnotationTypesLoading] = useState(false);
  const [annotationTypesError, setAnnotationTypesError] = useState<
    string | null
  >(null);
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();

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
      if (event.key === "Escape") setOpen(false);
    };

    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [open]);

  return (
    <>
      <AppButton
        type="button"
        onClick={() => setOpen((previous) => !previous)}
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
            aria-label={t("drawer.expertSearch")}
            className="app-expert-search-popover app-dropdown-panel"
          >
            <div className="app-dropdown-panel-content space-y-3">
              <div className="app-dropdown-panel-title flex items-center justify-between">
                <h2 className="text-base font-semibold">
                  {t("drawer.expertSearch")}
                </h2>
                <IconButton
                  label={t("common.close")}
                  onClick={() => setOpen(false)}
                  className="p-1"
                >
                  <XMarkIcon className="h-5 w-5" />
                </IconButton>
              </div>
              <div>
                <label className={FORM_LABEL_CLASS}>
                  {t("filter.regestType")}
                </label>
                <select
                  value={activeType}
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
              <div>
                <label className={FORM_LABEL_CLASS}>
                  {t("filter.sortBy")}
                </label>
                <select
                  value={activeSortBy}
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
              </div>
              <label className="flex cursor-pointer items-center gap-2">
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
              <label className="flex cursor-pointer items-center gap-2">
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
              <section aria-labelledby="annotation-labels-title">
                <h3
                  id="annotation-labels-title"
                  className={FORM_LABEL_CLASS}
                >
                  {t("drawer.annotationLabels")}
                </h3>
                {annotationTypesLoading ? (
                  <p className="app-dropdown-panel-text">
                    {t("common.loading")}
                  </p>
                ) : annotationTypesError ? (
                  <p role="alert" className="app-dropdown-panel-text">
                    {annotationTypesError}
                  </p>
                ) : annotationTypes ? (
                  <div className="mt-2 space-y-3">
                    <div>
                      <h4 className="text-xs font-medium">
                        {t("drawer.headerEntityLabels")}
                      </h4>
                      {annotationTypes.header_entities.length ? (
                        <ul className="mt-1 list-inside list-disc text-xs app-text-muted">
                          {annotationTypes.header_entities.map((label) => (
                            <li key={label}>{label}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="app-dropdown-panel-text">
                          {t("drawer.noAnnotationLabels")}
                        </p>
                      )}
                    </div>
                    <div>
                      <h4 className="text-xs font-medium">
                        {t("drawer.subentryEntityLabels")}
                      </h4>
                      {annotationTypes.subentry_entities.length ? (
                        <ul className="mt-1 list-inside list-disc text-xs app-text-muted">
                          {annotationTypes.subentry_entities.map((label) => (
                            <li key={label}>{label}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="app-dropdown-panel-text">
                          {t("drawer.noAnnotationLabels")}
                        </p>
                      )}
                    </div>
                  </div>
                ) : null}
              </section>
            </div>
          </div>,
          document.body
        )}
    </>
  );
}
