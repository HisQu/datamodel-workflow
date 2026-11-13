import React from "react";
import { ChevronDownIcon, ExclamationCircleIcon } from "@heroicons/react/20/solid";
import { IRegestaEntry, RegestTypeFilter } from "../../types/regestTypes";
import AppButton from "../ui/AppButton";
import HoverTooltip from "../ui/HoverTooltip";
import IconButton from "../ui/IconButton";
import { TrashIcon } from "@heroicons/react/24/outline";
import { formatRegestId } from "../../utils/regestIdFormatter";

type DeleteTarget = {
  kind: "annotated" | "ontology";
  regestId: string;
  version: string;
  generationPlaceholder?: boolean;
};

interface RegestListProps {
  groupedRegests: Map<string, IRegestaEntry[]>;
  activeType: RegestTypeFilter;
  selectedId: string | null;
  useShortRegestIds: boolean;
  expandedRegests: Set<string>;
  expandedOntologyVersions: Set<string>;
  hasMore: boolean;
  loadingMore: boolean;
  isSearchResult?: boolean;
  onSelectRegest: (entry: IRegestaEntry) => void;
  onSelectAnnotation: (originalId: string, ontologyVersion: string, annotationVersion: string) => void;
  onToggleExpanded: (regestId: string) => void;
  onToggleOntologyVersionExpanded: (ontologyVersionKey: string) => void;
  onRequestDelete?: (target: DeleteTarget) => void;
  onLoadMore?: () => void;
  onClearSearch?: () => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

function classNames(...classes: string[]) {
  return classes.filter(Boolean).join(" ");
}

function hasVersionDropdown(activeType: RegestTypeFilter, versions: IRegestaEntry[]): boolean {
  if (versions.length > 1) {
    return true;
  }
  if (activeType !== "ontology" || versions.length !== 1) {
    return false;
  }
  const firstVersion = versions[0];
  const annotationVersionCount = firstVersion?.regesta.ontology?.annotation_versions?.length ?? 0;
  return annotationVersionCount > 1;
}

function isGenerationPlaceholder(entry: IRegestaEntry): boolean {
  return Boolean(entry.regesta.generation_placeholder || entry.regesta.ontology?.generation_placeholder);
}

export default function RegestList({
  groupedRegests,
  activeType,
  selectedId,
  useShortRegestIds,
  expandedRegests,
  expandedOntologyVersions,
  hasMore,
  loadingMore,
  isSearchResult = false,
  onSelectRegest,
  onSelectAnnotation,
  onToggleExpanded,
  onToggleOntologyVersionExpanded,
  onRequestDelete,
  onLoadMore,
  onClearSearch,
  t,
}: RegestListProps) {
  const selectedOriginalId = selectedId ? selectedId.split("_")[0] : null;

  const topLevelItemClass = (isActive: boolean) =>
    classNames(
      "app-nav-item group flex flex-1 items-center justify-between px-3 py-2 text-sm font-semibold",
      isActive ? "app-nav-item-active" : ""
    );

  const versionItemClass = (isActive: boolean) =>
    classNames(
      "app-nav-item group flex flex-1 items-center px-3 py-1.5 text-sm",
      isActive ? "app-nav-item-active" : ""
    );

  return (
    <ul className="space-y-1">
      {Array.from(groupedRegests.entries()).map(([originalID, versions]) => {
        const dropdown = hasVersionDropdown(activeType, versions);
        const deleteKind: DeleteTarget["kind"] | null =
          activeType === "annotated" ? "annotated" : activeType === "ontology" ? "ontology" : null;

        const topLevelVersion =
          deleteKind === "ontology"
            ? versions[0]?.regesta.ontology?.version
            : deleteKind === "annotated"
              ? versions[0]?.regesta.annotation_guideline_delta?.version
              : undefined;
        const topLevelGenerationPlaceholder = versions.some(isGenerationPlaceholder);

        const showTopLevelDelete = Boolean(onRequestDelete && deleteKind && topLevelVersion && !dropdown);

        return (
          <li key={originalID}>
            <div className="space-y-0.5">
              <div className="flex items-center">
                <button
                  onClick={() => onSelectRegest(versions[0])}
                  className={topLevelItemClass(selectedOriginalId === originalID)}
                >
                  {t("drawer.regestLabel", { id: formatRegestId(originalID, useShortRegestIds) })}
                  <div className="flex items-center">
                    {versions[0].hasConflicts ? (
                      <HoverTooltip width="sm" className="mr-2" tooltip={t("drawer.regestConflict")}>
                        <ExclamationCircleIcon className="app-status-text-warning h-5 w-5" aria-hidden="true" />
                      </HoverTooltip>
                    ) : null}
                    {topLevelGenerationPlaceholder ? (
                      <ExclamationCircleIcon className="app-status-text-warning mr-2 h-5 w-5" aria-hidden="true" />
                    ) : null}
                  </div>
                </button>

                {showTopLevelDelete ? (
                  <IconButton
                    onClick={() => {
                      if (!deleteKind || !topLevelVersion) {
                        return;
                      }
                      onRequestDelete?.({
                        kind: deleteKind,
                        regestId: originalID,
                        version: topLevelVersion,
                        generationPlaceholder: topLevelGenerationPlaceholder,
                      });
                    }}
                    className="app-action-link-muted"
                    label={t("drawer.delete")}
                  >
                    <TrashIcon className="h-4 w-4" />
                  </IconButton>
                ) : null}

                {dropdown ? (
                  <IconButton
                    onClick={(event) => {
                      event.stopPropagation();
                      onToggleExpanded(originalID);
                    }}
                    className="app-action-link-muted"
                    label={t("drawer.navigation")}
                  >
                    <ChevronDownIcon
                      className={`h-5 w-5 transform transition-transform ${expandedRegests.has(originalID) ? "rotate-180" : ""
                        }`}
                    />
                  </IconButton>
                ) : null}
              </div>

              {expandedRegests.has(originalID) && dropdown ? (
                <div className="app-nav-indent ml-4 space-y-1 border-l-2 pl-2">
                  {activeType === "ontology" ? (
                    versions.map((version, index) => {
                      const ontologyVersion = version.regesta.ontology?.version || "";
                      const ontologyVersionKey = `${originalID}-ont-${ontologyVersion || index}`;
                      const generationPlaceholder = isGenerationPlaceholder(version);

                      return (
                        <div key={ontologyVersionKey} className="space-y-1">
                          <div className="flex items-center">
                            <button
                              onClick={() => onSelectRegest(version)}
                              className={versionItemClass(selectedId === version.id || selectedId === originalID)}
                            >
                              <span className="flex min-w-0 items-center gap-1">
                                <span className="truncate">
                                  {t("drawer.versionLabel", {
                                    version: ontologyVersion || t("drawer.na"),
                                  })}
                                </span>
                                {generationPlaceholder ? (
                                  <ExclamationCircleIcon className="app-status-text-warning h-4 w-4 flex-none" aria-hidden="true" />
                                ) : null}
                              </span>
                            </button>
                            {onRequestDelete && ontologyVersion ? (
                              <IconButton
                                onClick={(event) => {
                                  event.stopPropagation();
                                  onRequestDelete({
                                    kind: "ontology",
                                    regestId: originalID,
                                    version: ontologyVersion,
                                    generationPlaceholder,
                                  });
                                }}
                                className="app-action-link-muted"
                                label={t("drawer.delete")}
                              >
                                <TrashIcon className="h-4 w-4" />
                              </IconButton>
                            ) : null}
                          </div>
                        </div>
                      );
                    })
                  ) : (
                    versions.map((version) => {
                      const annotationVersion = version.regesta.annotation_guideline_delta?.version || "";
                      const generationPlaceholder = isGenerationPlaceholder(version);
                      return (
                        <div
                          key={`${originalID}-${annotationVersion || "N/A"}`}
                          className="flex items-center"
                        >
                          <button
                            onClick={() => onSelectRegest(version)}
                            className={versionItemClass(selectedId === version.id)}
                          >
                            <span className="flex min-w-0 items-center gap-1">
                              <span className="truncate">
                                {t("drawer.versionLabel", {
                                  version: annotationVersion || t("drawer.na"),
                                })}
                              </span>
                              {generationPlaceholder ? (
                                <ExclamationCircleIcon className="app-status-text-warning h-4 w-4 flex-none" aria-hidden="true" />
                              ) : null}
                            </span>
                          </button>
                          {onRequestDelete && annotationVersion ? (
                            <IconButton
                              onClick={(event) => {
                                event.stopPropagation();
                                onRequestDelete({
                                  kind: "annotated",
                                  regestId: originalID,
                                  version: annotationVersion,
                                  generationPlaceholder,
                                });
                              }}
                              className="app-action-link-muted"
                              label={t("drawer.delete")}
                            >
                              <TrashIcon className="h-4 w-4" />
                            </IconButton>
                          ) : null}
                        </div>
                      );
                    })
                  )}
                </div>
              ) : null}
            </div>
          </li>
        );
      })}

      {hasMore ? (
        <li className="flex justify-center pt-4">
          <AppButton
            onClick={onLoadMore}
            disabled={loadingMore}
            size="sm"
            variant="secondary"
          >
            {loadingMore ? t("drawer.loadingMore") : t("drawer.loadMore")}
          </AppButton>
        </li>
      ) : null}
      {isSearchResult ? (
        <li className="flex justify-center pt-2">
          <AppButton
            onClick={onClearSearch}
            size="sm"
            variant="secondary"
          >
            {t("drawer.clearSearch")}
          </AppButton>
        </li>
      ) : null}
    </ul>
  );
}
