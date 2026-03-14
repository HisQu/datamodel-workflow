import React from "react";
import { ChevronDownIcon, ExclamationCircleIcon } from "@heroicons/react/20/solid";
import { IRegestaEntry, RegestType } from "../../types/regestTypes";
import AppButton from "../ui/AppButton";
import HoverTooltip from "../ui/HoverTooltip";
import IconButton from "../ui/IconButton";

interface RegestListProps {
  groupedRegests: Map<string, IRegestaEntry[]>;
  activeType: RegestType;
  selectedId: string | null;
  expandedRegests: Set<string>;
  expandedOntologyVersions: Set<string>;
  hasMore: boolean;
  loadingMore: boolean;
  onSelectRegest: (entry: IRegestaEntry) => void;
  onSelectAnnotation: (originalId: string, ontologyVersion: string, annotationVersion: string) => void;
  onToggleExpanded: (regestId: string) => void;
  onToggleOntologyVersionExpanded: (ontologyVersionKey: string) => void;
  onLoadMore?: () => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

function classNames(...classes: string[]) {
  return classes.filter(Boolean).join(" ");
}

function hasVersionDropdown(activeType: RegestType, versions: IRegestaEntry[]): boolean {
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

export default function RegestList({
  groupedRegests,
  activeType,
  selectedId,
  expandedRegests,
  expandedOntologyVersions,
  hasMore,
  loadingMore,
  onSelectRegest,
  onSelectAnnotation,
  onToggleExpanded,
  onToggleOntologyVersionExpanded,
  onLoadMore,
  t,
}: RegestListProps) {
  const selectedOriginalId = selectedId ? selectedId.split("_")[0] : null;

  const topLevelItemClass = (isActive: boolean) =>
    classNames(
      "app-nav-item group flex w-full items-center justify-between px-3 py-2 text-sm font-semibold",
      isActive ? "app-nav-item-active" : ""
    );

  const versionItemClass = (isActive: boolean) =>
    classNames(
      "app-nav-item group flex w-full items-center px-3 py-1.5 text-sm",
      isActive ? "app-nav-item-active" : ""
    );

  const annotationItemClass = (isActive: boolean) =>
    classNames(
      "app-nav-item group flex w-full items-center px-2 py-1 text-xs",
      isActive ? "app-nav-item-active" : ""
    );

  return (
    <ul className="space-y-1">
      {Array.from(groupedRegests.entries()).map(([originalID, versions]) => (
        <li key={originalID}>
          <div className="space-y-0.5">
            <div className="flex items-center">
              <button
                onClick={() => onSelectRegest(versions[0])}
                className={topLevelItemClass(selectedOriginalId === originalID)}
              >
                <span className="truncate">{t("drawer.regestLabel", { id: originalID })}</span>
                <div className="flex items-center">
                  {versions[0].hasConflicts ? (
                    <HoverTooltip width="sm" className="mr-2" tooltip={t("drawer.regestConflict")}>
                      <ExclamationCircleIcon className="app-status-text-warning h-5 w-5" aria-hidden="true" />
                    </HoverTooltip>
                  ) : null}
                </div>
              </button>

              {hasVersionDropdown(activeType, versions) ? (
                <IconButton
                  onClick={(event) => {
                    event.stopPropagation();
                    onToggleExpanded(originalID);
                  }}
                  className="app-action-link-muted"
                  label={t("drawer.navigation")}
                >
                  <ChevronDownIcon
                    className={`h-5 w-5 transform transition-transform ${
                      expandedRegests.has(originalID) ? "rotate-180" : ""
                    }`}
                  />
                </IconButton>
              ) : null}
            </div>

            {expandedRegests.has(originalID) && hasVersionDropdown(activeType, versions) ? (
              <div className="app-nav-indent ml-4 space-y-1 border-l-2 pl-2">
                {activeType === "ontology" ? (
                  versions.map((version, index) => {
                    const ontologyVersion = version.regesta.ontology?.version || "";
                    const ontologyVersionKey = `${originalID}-ont-${ontologyVersion || index}`;
                    const annotationVersions = version.regesta.ontology?.annotation_versions || [];
                    const hasAnnotations = annotationVersions.length > 0;

                    return (
                      <div key={ontologyVersionKey} className="space-y-1">
                        {versions.length > 1 ? (
                          <div className="flex items-center">
                            <button
                              onClick={() => onSelectRegest(version)}
                              className={classNames(
                                "flex-1",
                                versionItemClass(selectedId === version.id || selectedId === originalID)
                              )}
                            >
                              <span className="truncate">
                                {t("drawer.versionLabel", {
                                  version: ontologyVersion || t("drawer.na"),
                                })}
                              </span>
                            </button>
                            {hasAnnotations ? (
                              <IconButton
                                onClick={(event) => {
                                  event.stopPropagation();
                                  onToggleOntologyVersionExpanded(ontologyVersionKey);
                                }}
                                className="app-action-link-muted p-1"
                                label={t("drawer.navigation")}
                              >
                                <ChevronDownIcon
                                  className={`h-4 w-4 transform transition-transform ${
                                    expandedOntologyVersions.has(ontologyVersionKey) ? "rotate-180" : ""
                                  }`}
                                />
                              </IconButton>
                            ) : null}
                          </div>
                        ) : null}

                        {hasAnnotations &&
                        (versions.length === 1 || expandedOntologyVersions.has(ontologyVersionKey)) ? (
                          <div
                            className={classNames(
                              "app-nav-indent space-y-0.5 border-l pl-2",
                              versions.length === 1 ? "" : "ml-4"
                            )}
                          >
                            {annotationVersions.map((annotationVersion) => {
                              const annotationSelectionId = `${originalID}_ont_${version.regesta.ontology!.version}_ann_${annotationVersion}`;
                              return (
                                <button
                                  key={annotationSelectionId}
                                  onClick={() =>
                                    onSelectAnnotation(originalID, version.regesta.ontology!.version, annotationVersion)
                                  }
                                  className={annotationItemClass(selectedId === annotationSelectionId)}
                                >
                                  <span className="truncate">
                                    {t("drawer.annotationVersionLabel", { version: annotationVersion })}
                                  </span>
                                </button>
                              );
                            })}
                          </div>
                        ) : null}
                      </div>
                    );
                  })
                ) : (
                  versions.map((version) => (
                    <button
                      key={`${originalID}-${version.regesta.annotation_guideline_delta?.version || "N/A"}`}
                      onClick={() => onSelectRegest(version)}
                      className={versionItemClass(selectedId === version.id)}
                    >
                      <span className="truncate">
                        {t("drawer.versionLabel", {
                          version: version.regesta.annotation_guideline_delta?.version || t("drawer.na"),
                        })}
                      </span>
                    </button>
                  ))
                )}
              </div>
            ) : null}
          </div>
        </li>
      ))}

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
    </ul>
  );
}
