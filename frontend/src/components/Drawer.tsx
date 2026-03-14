import React, { useMemo, useState } from "react";
import { IRegestaEntry, RegestType } from "../types/regestTypes";
import Filter, { FilterSettings } from "./Filter";
import BatchE2EDialog from "./BatchE2EDialog";
import RegestExportDialog from "./RegestExportDialog";
import { useAuth } from "../auth/AuthContext";
import { compareVersionLikeDesc } from "../utils/versionSort";
import { useTranslation } from "react-i18next";
import { apiUrl } from "../config/api";
import DrawerSidebarControls from "./drawer/DrawerSidebarControls";
import DrawerTopBar from "./drawer/DrawerTopBar";
import RegestList from "./drawer/RegestList";

interface NavigationDrawerProps {
  regestaList: IRegestaEntry[];
  selectedRegestaId?: string | null;
  onSelectRegesta: (regestaEntry: IRegestaEntry, fromSearch?: boolean) => void;
  onSelectRandomRegest?: () => Promise<void>;
  onLoadMore?: () => void;
  hasMore?: boolean;
  loadingMore?: boolean;
  currentPage?: number;
  totalPages?: number;
  activeType: RegestType;
  activeSortBy: "id" | "created_at" | "version";
  onApplyFilters: (filters: { type: RegestType; sortBy: "id" | "created_at" | "version" }) => void;
  onLogout?: () => void;
  onDataUpdate?: () => Promise<void>;
  children: React.ReactNode;
}

function classNames(...classes: string[]) {
  return classes.filter(Boolean).join(" ");
}

const NavigationDrawer: React.FC<NavigationDrawerProps> = ({
  regestaList,
  selectedRegestaId = null,
  onSelectRegesta,
  onSelectRandomRegest,
  onLoadMore,
  hasMore = false,
  loadingMore = false,
  currentPage = 1,
  totalPages = 1,
  activeType,
  activeSortBy,
  onApplyFilters,
  onDataUpdate,
  children,
}) => {
  const { fetchJSON } = useAuth();
  const { t } = useTranslation();

  const [open, setOpen] = React.useState(() => {
    const saved = localStorage.getItem("drawerOpen");
    return saved ? JSON.parse(saved) : false;
  });
  const [selectedId, setSelectedId] = React.useState<string | null>(null);
  const [expandedRegests, setExpandedRegests] = useState<Set<string>>(new Set());
  const [expandedOntologyVersions, setExpandedOntologyVersions] = useState<Set<string>>(new Set());

  const [filterOpen, setFilterOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [randomLoading, setRandomLoading] = useState(false);
  const [randomError, setRandomError] = useState<string | null>(null);
  const [batchDialogOpen, setBatchDialogOpen] = useState(false);
  const [exportDialogOpen, setExportDialogOpen] = useState(false);
  const loadingLabel = t("common.loading");

  React.useEffect(() => {
    localStorage.setItem("drawerOpen", JSON.stringify(open));
  }, [open]);

  React.useEffect(() => {
    setSelectedId(selectedRegestaId);
  }, [selectedRegestaId]);

  const groupedRegests = useMemo(() => {
    const groups = new Map<string, IRegestaEntry[]>();
    regestaList.forEach((regest) => {
      if (regest.type !== activeType) {
        return;
      }
      const originalId = regest.id.split("_")[0];
      if (!groups.has(originalId)) {
        groups.set(originalId, []);
      }
      groups.get(originalId)!.push(regest);
    });

    groups.forEach((versions) => {
      if (activeType === "ontology") {
        versions.sort((left, right) =>
          compareVersionLikeDesc(left.regesta.ontology?.version || "", right.regesta.ontology?.version || "")
        );
      } else {
        versions.sort((left, right) =>
          compareVersionLikeDesc(
            left.regesta.annotation_guideline_delta?.version || "",
            right.regesta.annotation_guideline_delta?.version || ""
          )
        );
      }
    });

    return groups;
  }, [activeType, regestaList]);

  const orderedOriginalIds = useMemo(() => Array.from(groupedRegests.keys()), [groupedRegests]);
  const hasLocalRandomCandidates = orderedOriginalIds.length > 0;
  const selectedOriginalId = selectedId ? selectedId.split("_")[0] : null;
  const selectedOriginalIndex = selectedOriginalId ? orderedOriginalIds.indexOf(selectedOriginalId) : -1;
  const hasPreviousRegest = selectedOriginalIndex > 0;
  const hasNextRegest =
    selectedOriginalIndex >= 0 && selectedOriginalIndex < orderedOriginalIds.length - 1;

  const selectRegestByIndex = (targetIndex: number) => {
    const targetOriginalId = orderedOriginalIds[targetIndex];
    if (!targetOriginalId) {
      return;
    }
    const targetVersions = groupedRegests.get(targetOriginalId);
    const targetEntry = targetVersions?.[0];
    if (!targetEntry) {
      return;
    }
    setSelectedId(targetEntry.id);
    onSelectRegesta(targetEntry);
  };

  const handleSelectPreviousRegest = () => {
    if (!hasPreviousRegest) {
      return;
    }
    selectRegestByIndex(selectedOriginalIndex - 1);
  };

  const handleSelectNextRegest = () => {
    if (!hasNextRegest) {
      return;
    }
    selectRegestByIndex(selectedOriginalIndex + 1);
  };

  const handleRegestaClick = (regestaEntry: IRegestaEntry) => {
    setSelectedId(regestaEntry.id);
    onSelectRegesta(regestaEntry);
  };

  const handleAnnotationClick = async (
    originalId: string,
    ontologyVersion: string,
    annotationVersion: string
  ) => {
    const annotationSelectionId = `${originalId}_ont_${ontologyVersion}_ann_${annotationVersion}`;
    const tempEntry: IRegestaEntry = {
      id: annotationSelectionId,
      type: "ontology",
      regesta: {
        full_text: loadingLabel,
        header: { text: loadingLabel, entities: [] },
        subentries: {},
        regest_type: "ontology",
        ontology: {
          version: ontologyVersion,
          explanation: loadingLabel,
          tbox: loadingLabel,
          abox: loadingLabel,
          annotation_versions: [],
        },
      },
    };

    try {
      const data = await fetchJSON<any>(
        apiUrl(`/api/regest/${originalId}/${ontologyVersion}/${annotationVersion}?regest_type=ontology`)
      );
      const fullRegestaEntry: IRegestaEntry = {
        ...tempEntry,
        regesta: {
          ...data.data,
          regest_type: data.type,
          competency_questions: data.data.competency_questions || [],
        },
      };
      setSelectedId(annotationSelectionId);
      onSelectRegesta(fullRegestaEntry, true);
    } catch {
      setSelectedId(annotationSelectionId);
      onSelectRegesta(tempEntry, true);
    }
  };

  const handleRandomSelection = async () => {
    if (randomLoading) {
      return;
    }

    if (hasLocalRandomCandidates) {
      const randomIndex = Math.floor(Math.random() * orderedOriginalIds.length);
      const targetOriginalId = orderedOriginalIds[randomIndex];
      const targetEntry = targetOriginalId ? groupedRegests.get(targetOriginalId)?.[0] : undefined;
      if (targetEntry) {
        setSelectedId(targetEntry.id);
        onSelectRegesta(targetEntry);
        return;
      }
    }

    if (!onSelectRandomRegest) {
      return;
    }

    setRandomLoading(true);
    setRandomError(null);
    try {
      await onSelectRandomRegest();
    } catch {
      setRandomError(t("drawer.randomFailed"));
    } finally {
      setRandomLoading(false);
    }
  };

  const handleSearch = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmedQuery = searchQuery.trim();
    if (!trimmedQuery) {
      return;
    }

    setSearchLoading(true);
    setSearchError(null);
    try {
      const data = await fetchJSON<any>(apiUrl(`/api/regest/${trimmedQuery}?regest_type=${activeType}`));
      if (data.success) {
        const searchResult: IRegestaEntry = {
          id: trimmedQuery,
          type: data.type as RegestType,
          regesta: {
            ...data.data,
            regest_type: data.type,
            competency_questions: data.data.competency_questions || [],
          },
          hasConflicts: false,
        };
        setSelectedId(searchResult.id);
        onSelectRegesta(searchResult, true);
        setSearchQuery("");
      }
    } catch {
      setSearchError(t("drawer.searchFailed"));
    } finally {
      setSearchLoading(false);
    }
  };

  return (
    <div className="app-shell flex h-screen overflow-hidden">
      <DrawerTopBar
        open={open}
        currentPage={currentPage}
        totalPages={totalPages}
        count={regestaList.length}
        hasPreviousRegest={hasPreviousRegest}
        hasNextRegest={hasNextRegest}
        onSelectPreviousRegest={handleSelectPreviousRegest}
        onSelectNextRegest={handleSelectNextRegest}
        onOpenDrawer={() => setOpen(true)}
        t={t}
      />

      <div
        className={classNames(
          "app-sidebar fixed inset-y-0 left-0 z-40 flex w-[200px] transform flex-col border-r transition-transform duration-300 ease-in-out",
          open ? "translate-x-0" : "-translate-x-full"
        )}
      >
      <DrawerSidebarControls
          randomEnabled={hasLocalRandomCandidates || Boolean(onSelectRandomRegest)}
          randomLoading={randomLoading}
          randomError={randomError}
          searchQuery={searchQuery}
          searchLoading={searchLoading}
          searchError={searchError}
          onRandom={handleRandomSelection}
          onCloseDrawer={() => setOpen(false)}
          onOpenBatchDialog={() => setBatchDialogOpen(true)}
          onOpenExportDialog={() => setExportDialogOpen(true)}
          onOpenFilterDialog={() => setFilterOpen(true)}
          onSearchQueryChange={setSearchQuery}
          onSearchSubmit={handleSearch}
          t={t}
        />

        <nav className="min-h-0 flex-1 overflow-y-auto px-2 pb-4">
          <RegestList
            groupedRegests={groupedRegests}
            activeType={activeType}
            selectedId={selectedId}
            expandedRegests={expandedRegests}
            expandedOntologyVersions={expandedOntologyVersions}
            hasMore={hasMore}
            loadingMore={loadingMore}
            onSelectRegest={handleRegestaClick}
            onSelectAnnotation={handleAnnotationClick}
            onToggleExpanded={(regestId) =>
              setExpandedRegests((previous) => {
                const next = new Set(previous);
                if (next.has(regestId)) {
                  next.delete(regestId);
                } else {
                  next.add(regestId);
                }
                return next;
              })
            }
            onToggleOntologyVersionExpanded={(versionKey) =>
              setExpandedOntologyVersions((previous) => {
                const next = new Set(previous);
                if (next.has(versionKey)) {
                  next.delete(versionKey);
                } else {
                  next.add(versionKey);
                }
                return next;
              })
            }
            onLoadMore={onLoadMore}
            t={t}
          />
        </nav>
      </div>

      <Filter
        isOpen={filterOpen}
        onClose={() => setFilterOpen(false)}
        currentTypes={activeType}
        currentSortBy={activeSortBy}
        onApplyFilters={(filters: FilterSettings) => {
          onApplyFilters(filters);
          setFilterOpen(false);
        }}
      />

      <BatchE2EDialog
        isOpen={batchDialogOpen}
        onClose={() => setBatchDialogOpen(false)}
        onDataUpdate={onDataUpdate}
      />
      <RegestExportDialog isOpen={exportDialogOpen} onClose={() => setExportDialogOpen(false)} />

      <main
        className={classNames(
          "app-main flex-1 overflow-auto",
          "transition-all duration-300 ease-in-out",
          "px-6 pt-16",
          open ? "ml-[240px]" : "ml-0"
        )}
      >
        {children}
      </main>
    </div>
  );
};

export default NavigationDrawer;
