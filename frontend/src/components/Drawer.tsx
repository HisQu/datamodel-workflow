import React, { useCallback, useMemo, useRef, useState } from "react";
import {
  FulltextScoringOption,
  IRegestaEntry,
  RegestType,
  RegestTypeFilter,
} from "../types/regestTypes";
import BatchE2EDialog from "./BatchE2EDialog";
import RegestExportDialog from "./RegestExportDialog";
import { useAuth } from "../auth/AuthContext";
import { compareVersionLikeDesc } from "../utils/versionSort";
import { useTranslation } from "react-i18next";
import { apiUrl } from "../config/api";
import { useOntologyBranch } from "../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../ontologyBranch/branchUrls";
import DrawerSidebarControls from "./drawer/DrawerSidebarControls";
import DrawerTopBar from "./drawer/DrawerTopBar";
import RegestList from "./drawer/RegestList";
import ConfirmDialog from "./ConfirmDialog";
import { AppButton } from "./ui";
import ModalShell from "./ui/ModalShell";
import { normalizeRegestIdInput } from "../utils/regestIdFormatter";
import {
  parseSearchQueryDirectives,
  resolveAnnotationLabels,
} from "../utils/searchQueryDirectives";

interface NavigationDrawerProps {
  regestaList: IRegestaEntry[];
  selectedRegestaId?: string | null;
  onSelectRegesta: (
    regestaEntry: IRegestaEntry,
    fromSearch?: boolean,
    preserveActiveType?: boolean
  ) => void;
  onSelectRandomRegest?: () => Promise<void>;
  hasPreviousRegest?: boolean;
  hasNextRegest?: boolean;
  navigationBusy?: boolean;
  onSelectPreviousRegest?: () => void | Promise<void>;
  onSelectNextRegest?: () => void | Promise<void>;
  dataUpdateSignal?: {
    sequence: number; // An increasing number indicating the order of updates so that we still track updates even if the context is the same as before
    context?: DataUpdateContext;
  } | null;
  onLoadMore?: () => void;
  hasMore?: boolean;
  loadingMore?: boolean;
  fulltextSearchResults?: IRegestaEntry[] | null;
  fulltextSearchLoading?: boolean;
  fulltextSearchLoadingMore?: boolean;
  fulltextSearchHasNext?: boolean;
  onFulltextSearch?: (
    query: string,
    searchOntologyBoxes?: boolean,
    headerAnnotationLabels?: string[],
    subentryAnnotationLabels?: string[],
    specificHeaderAnnotationLabels?: string[],
    specificHeaderAnnotationValues?: string[],
    specificSubentryAnnotationLabels?: string[],
    specificSubentryAnnotationValues?: string[],
    scoringOption?: FulltextScoringOption,
    regestType?: RegestTypeFilter
  ) => Promise<void>;
  onLoadMoreFulltextSearchResults?: (query: string) => void;
  onClearFulltextSearch?: () => void;
  activeType: RegestTypeFilter;
  activeSortBy: "id" | "created_at" | "version";
  onApplyFilters: (filters: { type: RegestTypeFilter; sortBy: "id" | "created_at" | "version" }) => void;
  onLogout?: () => void;
  onDataUpdate?: (context?: DataUpdateContext) => Promise<void>;
  appView?: "regest" | "ontology" | "split";
  onAppViewChange?: (nextView: "regest" | "ontology" | "split") => void;
  children: React.ReactNode;
}

function classNames(...classes: string[]) {
  return classes.filter(Boolean).join(" ");
}

type DeleteKind = "annotated" | "ontology" | "both";

type DataUpdateContext =
  | {
      source: "delete";
      regestId?: string;
      version?: string;
      deletedKind: DeleteKind;
    }
  | {
      source: "annotation-accept";
      regestId: string;
      version: string;
    };

type PendingDelete = {
  kind: DeleteKind,
  regestId: string;
  version: string;
  generationPlaceholder?: boolean;
};

type MetadataItem = {
  id: string;
  type: RegestType;
  version?: string | null;
  linked_annotations?: { version: string }[];
  generation_placeholder?: boolean;
};

type MetadataResponse = {
  items: MetadataItem[];
};

function metadataItemToEntry(item: MetadataItem, loadingLabel: string): IRegestaEntry {
  const entryId = item.version ? `${item.id}_v${item.version}` : item.id;

  return {
    id: entryId,
    type: item.type,
    regesta: {
      full_text: loadingLabel,
      header: { text: loadingLabel, entities: [] },
      subentries: {},
      regest_type: item.type,
      competency_questions: [],
      generation_placeholder: item.type === "ontology" ? false : Boolean(item.generation_placeholder),
      ...(item.version && item.type === "ontology"
        ? {
          ontology: {
            version: item.version,
            explanation: loadingLabel,
            tbox: loadingLabel,
            abox: loadingLabel,
            annotation_versions: item.linked_annotations?.map((annotation) => annotation.version) || [],
            generation_placeholder: Boolean(item.generation_placeholder),
          },
        }
        : {}),
      ...(item.version && item.type === "annotated"
        ? {
          annotation_guideline_delta: {
            version: item.version,
            changes_summary: `Annotation version ${item.version}`,
          },
        }
        : {}),
    },
    hasConflicts: false,
  };
}

const NavigationDrawer: React.FC<NavigationDrawerProps> = ({
  regestaList,
  selectedRegestaId = null,
  onSelectRegesta,
  onSelectRandomRegest,
  hasPreviousRegest = false,
  hasNextRegest = false,
  navigationBusy = false,
  onSelectPreviousRegest,
  onSelectNextRegest,
  dataUpdateSignal = null,
  onLoadMore,
  hasMore = false,
  loadingMore = false,
  fulltextSearchResults = null,
  fulltextSearchLoading = false,
  fulltextSearchLoadingMore = false,
  fulltextSearchHasNext = false,
  onFulltextSearch,
  onLoadMoreFulltextSearchResults,
  onClearFulltextSearch,
  activeType,
  activeSortBy,
  onApplyFilters,
  onDataUpdate,
  appView = "regest",
  onAppViewChange,
  children,
}) => {
  const { fetchJSON, permissionLevel } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const { t } = useTranslation();

  const [open, setOpen] = React.useState(() => {
    const saved = localStorage.getItem("drawerOpen");
    return saved ? JSON.parse(saved) : false;
  });
  const [selectedId, setSelectedId] = React.useState<string | null>(null);
  const [useShortRegestIds, setUseShortRegestIds] = useState(() => {
    const saved = localStorage.getItem("useShortRegestIds");
    return saved ? JSON.parse(saved) : false;
  });
  const [searchOntologyBoxes, setSearchOntologyBoxes] = useState(false);
  const [scoringOption, setScoringOption] =
    useState<FulltextScoringOption>("constant");
  const [headerAnnotationLabels, setHeaderAnnotationLabels] = useState<string[]>([]);
  const [subentryAnnotationLabels, setSubentryAnnotationLabels] = useState<string[]>([]);
  const [expandedRegests, setExpandedRegests] = useState<Set<string>>(new Set());
  const [expandedOntologyVersions, setExpandedOntologyVersions] = useState<Set<string>>(new Set());

  const [searchQuery, setSearchQuery] = useState("");
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchResultEntries, setSearchResultEntries] = useState<IRegestaEntry[] | null>(null);
  const [searchResultType, setSearchResultType] = useState<RegestType | null>(null);
  const [activeSearchRegestId, setActiveSearchRegestId] = useState<string | null>(null);
  const [searchRestoreFilter, setSearchRestoreFilter] = useState<{
    type: RegestTypeFilter;
    sortBy: "id" | "created_at" | "version";
  } | null>(null);
  const lastHandledDataUpdateSequenceRef = useRef(0);
  const [fulltextSearchQuery, setFulltextSearchQuery] = useState("");
  const [randomLoading, setRandomLoading] = useState(false);
  const [randomError, setRandomError] = useState<string | null>(null);
  const [batchDialogOpen, setBatchDialogOpen] = useState(false);
  const [exportDialogOpen, setExportDialogOpen] = useState(false);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<PendingDelete | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [unauthorizedDeleteDialogOpen, setUnauthorizedDeleteDialogOpen] = useState(false);
  const loadingLabel = t("common.loading");

  React.useEffect(() => {
    localStorage.setItem("drawerOpen", JSON.stringify(open));
  }, [open]);

  React.useEffect(() => {
    setSelectedId(selectedRegestaId);
  }, [selectedRegestaId]);

  React.useEffect(() => {
    setSelectedId(null);
    setSearchResultEntries(null);
    setSearchResultType(null);
    setActiveSearchRegestId(null);
    setSearchQuery("");
    setSearchError(null);
    setSearchRestoreFilter(null);
    setFulltextSearchQuery("");
    setExpandedRegests(new Set());
    setExpandedOntologyVersions(new Set());
  }, [activeBranch]);

  React.useEffect(() => {
    localStorage.setItem("useShortRegestIds", JSON.stringify(useShortRegestIds));
  }, [useShortRegestIds]);

  const isFulltextSearchMode = Boolean(fulltextSearchResults);
  const effectiveListType = isFulltextSearchMode
    ? null
    : searchResultType ?? activeType;
  const effectiveRegestaList = useMemo(
    () =>
      isFulltextSearchMode
        ? fulltextSearchResults || []
        : searchResultEntries ?? regestaList,
    [fulltextSearchResults, isFulltextSearchMode, regestaList, searchResultEntries]
  );
  const isSearchResultMode = isFulltextSearchMode || Boolean(searchResultEntries && searchResultType);

  const groupedRegests = useMemo(() => {
    const groups = new Map<string, IRegestaEntry[]>();
    effectiveRegestaList.forEach((regest) => {
      if (effectiveListType && effectiveListType !== "all" && regest.type !== effectiveListType) {
        return;
      }
      const originalId = regest.id.split("_")[0];
      if (!groups.has(originalId)) {
        groups.set(originalId, []);
      }
      groups.get(originalId)!.push(regest);
    });

    groups.forEach((versions) => {
      const groupType = versions[0]?.type ?? activeType;
      if (groupType === "ontology") {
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
  }, [activeType, effectiveListType, effectiveRegestaList]);

  const handleSelectPrevious = () => {
    if (!onSelectPreviousRegest || !hasPreviousRegest || navigationBusy) {
      return;
    }
    void onSelectPreviousRegest();
  };

  const handleSelectNext = () => {
    if (!onSelectNextRegest || !hasNextRegest || navigationBusy) {
      return;
    }
    void onSelectNextRegest();
  };

  const handleRegestaClick = (regestaEntry: IRegestaEntry) => {
    setSelectedId(regestaEntry.id);
    onSelectRegesta(regestaEntry, false, isSearchResultMode);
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
          generation_placeholder: false,
        },
      },
    };

    try {
      const data = await fetchJSON<any>(
        apiUrl(
          withBranchQuery(
            `/api/regest/${originalId}/${ontologyVersion}/${annotationVersion}?regest_type=ontology`,
            activeBranch
          )
        )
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
      onSelectRegesta(fullRegestaEntry, true, isSearchResultMode);
    } catch {
      setSelectedId(annotationSelectionId);
      onSelectRegesta(tempEntry, true, isSearchResultMode);
    }
  };

  const handleRandomSelection = async () => {
    if (randomLoading || !onSelectRandomRegest) {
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

  const refreshSearchResults = useCallback(async (
    normalizedRegestId: string,
    options: {
      selectResult?: boolean;
      showLoading?: boolean;
      rememberRestoreFilter?: boolean;
      restoreFilterType?: RegestTypeFilter;
    } = {}
  ) => {
    const {
      selectResult = false,
      showLoading = false,
      rememberRestoreFilter = false,
      restoreFilterType = activeType,
    } = options;

    if (showLoading) {
      setSearchLoading(true);
    }
    setSearchError(null);
    try {
      const data = await fetchJSON<any>(
        apiUrl(withBranchQuery(`/api/regest/${normalizedRegestId}`, activeBranch))
      );
      if (!data?.success || !data?.data) {
        setSearchError(t("drawer.searchFailed"));
        return;
      }

      const resolvedType: RegestType =
        data.type === "raw" || data.type === "annotated" || data.type === "ontology"
          ? data.type
          : "raw";
      const resolvedVersion =
        resolvedType === "ontology"
          ? data.data.ontology?.version
          : resolvedType === "annotated"
            ? data.data.annotation_guideline_delta?.version
            : undefined;
      const selectedSearchResultId = resolvedVersion
        ? `${normalizedRegestId}_v${resolvedVersion}`
        : normalizedRegestId;

      const searchResult: IRegestaEntry = {
        id: selectedSearchResultId,
        type: resolvedType,
        regesta: {
          ...data.data,
          regest_type: resolvedType,
          competency_questions: data.data.competency_questions || [],
        },
        hasConflicts: false,
      };

      // Then fetch metadata for all regests with the same ID to find all versions
      const metadataResponse = await fetchJSON<MetadataResponse>(
        apiUrl(
          withBranchQuery(
            `/api/regests/metadata?regest_type=${encodeURIComponent(
              resolvedType
            )}&sort_by=version&page=1&page_size=200&regest_id=${encodeURIComponent(normalizedRegestId)}`,
            activeBranch
          )
        )
      );

      let nextSearchResultEntries =
        metadataResponse.items
          ?.filter((item) => item.id === normalizedRegestId && item.type === resolvedType)
          .map((item) => metadataItemToEntry(item, loadingLabel)) || [];

      if (nextSearchResultEntries.length === 0) {
        nextSearchResultEntries = [searchResult];
      } else if (!nextSearchResultEntries.some((entry) => entry.id === searchResult.id)) {
        nextSearchResultEntries = [searchResult, ...nextSearchResultEntries];
      } else {
        nextSearchResultEntries = nextSearchResultEntries.map((entry) =>
          entry.id === searchResult.id ? searchResult : entry
        );
      }

      setSearchResultEntries(nextSearchResultEntries);
      setSearchResultType(resolvedType);
      setActiveSearchRegestId(normalizedRegestId);
      if (rememberRestoreFilter) {
        setSearchRestoreFilter((previous) => previous ?? { type: restoreFilterType, sortBy: activeSortBy });
      }
      setExpandedRegests((previous) => {
        const next = new Set(previous);
        if (nextSearchResultEntries.length > 1) {
          next.add(normalizedRegestId);
        }
        return next;
      });
      if (selectResult) {
        setSelectedId(searchResult.id);
        onSelectRegesta(searchResult, true, true);
      }
    } catch {
      setSearchError(t("drawer.searchFailed"));
    } finally {
      if (showLoading) {
        setSearchLoading(false);
      }
    }
  }, [activeBranch, activeSortBy, activeType, fetchJSON, loadingLabel, onSelectRegesta, t]);

  // guard against multiple updates with the same context, but different sequence numbers
  React.useEffect(() => {
    if (
      !dataUpdateSignal ||
      !activeSearchRegestId ||
      lastHandledDataUpdateSequenceRef.current === dataUpdateSignal.sequence
    ) {
      return;
    }

    const updatedRegestId = dataUpdateSignal.context?.regestId;
    lastHandledDataUpdateSequenceRef.current = dataUpdateSignal.sequence;
    if (updatedRegestId && updatedRegestId !== activeSearchRegestId) {
      return;
    }

    void refreshSearchResults(activeSearchRegestId);
  }, [activeSearchRegestId, dataUpdateSignal, refreshSearchResults]);

  const handleSearch = async (event: React.FormEvent) => {
    event.preventDefault();
    let parsedQuery: ReturnType<typeof parseSearchQueryDirectives>;
    try {
      parsedQuery = parseSearchQueryDirectives(searchQuery.trim());
    } catch {
      setSearchError(t("drawer.unknownSearchDirective"));
      return;
    }

    if (parsedQuery.clear) {
      onApplyFilters({ type: "all", sortBy: activeSortBy });
      setScoringOption("constant");
      setSearchOntologyBoxes(false);
      setHeaderAnnotationLabels([]);
      setSubentryAnnotationLabels([]);
      onClearFulltextSearch?.();
      setFulltextSearchQuery("");
      setSearchResultEntries(null);
      setSearchResultType(null);
      setActiveSearchRegestId(null);
      setSearchRestoreFilter(null);
      setSearchQuery("");
      setSearchError(null);
      return;
    }

    setSearchError(null);
    const trimmedQuery = parsedQuery.query;
    const nextType = parsedQuery.regestType ?? activeType;
    const nextScoringOption = parsedQuery.scoringOption ?? scoringOption;
    const nextSearchOntologyBoxes =
      parsedQuery.searchOntologyBoxes ?? searchOntologyBoxes;
    let nextHeaderAnnotationLabels =
      parsedQuery.headerAnnotationLabels ?? headerAnnotationLabels;
    let nextSubentryAnnotationLabels =
      parsedQuery.subentryAnnotationLabels ?? subentryAnnotationLabels;
    let nextSpecificHeaderAnnotationLabels =
      parsedQuery.specificHeaderAnnotationLabels ?? [];
    let nextSpecificHeaderAnnotationValues =
      parsedQuery.specificHeaderAnnotationValues ?? [];
    let nextSpecificSubentryAnnotationLabels =
      parsedQuery.specificSubentryAnnotationLabels ?? [];
    let nextSpecificSubentryAnnotationValues =
      parsedQuery.specificSubentryAnnotationValues ?? [];

    if (
      parsedQuery.headerAnnotationLabels !== undefined ||
      parsedQuery.subentryAnnotationLabels !== undefined ||
      parsedQuery.specificHeaderAnnotationLabels !== undefined ||
      parsedQuery.specificSubentryAnnotationLabels !== undefined
    ) {
      try {
        const annotationTypes = await fetchJSON<{
          success: boolean;
          header_entities: string[];
          subentry_entities: string[];
        }>(
          apiUrl(
            withBranchQuery("/api/regests/annotation-types", activeBranch)
          )
        );
        if (!annotationTypes?.success) {
          throw new Error(t("drawer.annotationLabelsLoadFailed"));
        }
        nextHeaderAnnotationLabels = resolveAnnotationLabels(
          nextHeaderAnnotationLabels,
          annotationTypes.header_entities
        );
        nextSubentryAnnotationLabels = resolveAnnotationLabels(
          nextSubentryAnnotationLabels,
          annotationTypes.subentry_entities
        );
        if (
          resolveAnnotationLabels(
            nextSpecificHeaderAnnotationLabels,
            annotationTypes.header_entities
          ).length !== nextSpecificHeaderAnnotationLabels.length
        ) {
          nextSpecificHeaderAnnotationLabels = [];
          nextSpecificHeaderAnnotationValues = [];
        }
        if (
          resolveAnnotationLabels(
            nextSpecificSubentryAnnotationLabels,
            annotationTypes.subentry_entities
          ).length !== nextSpecificSubentryAnnotationLabels.length
        ) {
          nextSpecificSubentryAnnotationLabels = [];
          nextSpecificSubentryAnnotationValues = [];
        }
      } catch {
        setSearchError(t("drawer.annotationLabelsLoadFailed"));
        return;
      }
    }

    if (parsedQuery.regestType !== undefined) {
      onApplyFilters({ type: nextType, sortBy: activeSortBy });
    }
    if (parsedQuery.scoringOption !== undefined) {
      setScoringOption(nextScoringOption);
    }
    if (parsedQuery.searchOntologyBoxes !== undefined) {
      setSearchOntologyBoxes(nextSearchOntologyBoxes);
    }
    if (parsedQuery.headerAnnotationLabels !== undefined) {
      setHeaderAnnotationLabels(nextHeaderAnnotationLabels);
    }
    if (parsedQuery.subentryAnnotationLabels !== undefined) {
      setSubentryAnnotationLabels(nextSubentryAnnotationLabels);
    }

    const hasAnnotationLabels =
      nextHeaderAnnotationLabels.length > 0 ||
      nextSubentryAnnotationLabels.length > 0 ||
      nextSpecificHeaderAnnotationLabels.length > 0 ||
      nextSpecificSubentryAnnotationLabels.length > 0;
    if (
      !trimmedQuery &&
      (!hasAnnotationLabels || nextSearchOntologyBoxes)
    ) {
      // An empty search field resets the search; a query of options only just applies them.
      if (!searchQuery.trim()) {
        handleClearSearch();
      }
      return;
    }

    setSearchLoading(true);

    const normalizedRegestId = normalizeRegestIdInput(trimmedQuery);

    if (!normalizedRegestId) {

      try {
        if (!onFulltextSearch) {
          setSearchError(t("drawer.searchFailed"));
          return;
        }
        setSearchResultEntries(null);
        setSearchResultType(null);
        setActiveSearchRegestId(null);
        setFulltextSearchQuery(trimmedQuery);
        await onFulltextSearch(
          trimmedQuery,
          nextSearchOntologyBoxes,
          nextHeaderAnnotationLabels,
          nextSubentryAnnotationLabels,
          nextSpecificHeaderAnnotationLabels,
          nextSpecificHeaderAnnotationValues,
          nextSpecificSubentryAnnotationLabels,
          nextSpecificSubentryAnnotationValues,
          nextScoringOption,
          nextType
        );
        setSearchQuery("");
      } catch {
        setSearchError(t("drawer.searchFailed"));
      } finally {
        setSearchLoading(false);
      }
    } else {
      await refreshSearchResults(normalizedRegestId, {
        selectResult: true,
        showLoading: true,
        rememberRestoreFilter: true,
        restoreFilterType: nextType,
      });
    }
  };

  const handleClearSearch = () => {
    if (isFulltextSearchMode) {
      onClearFulltextSearch?.();
      setFulltextSearchQuery("");
    }
    setSearchResultEntries(null);
    setSearchResultType(null);
    setActiveSearchRegestId(null);
    setSearchQuery("");
    setSearchError(null);

    if (
      searchRestoreFilter &&
      (searchRestoreFilter.type !== activeType || searchRestoreFilter.sortBy !== activeSortBy)
    ) {
      onApplyFilters(searchRestoreFilter);
    }
    setSearchRestoreFilter(null);
  };

  const openDeleteDialog = (target: PendingDelete) => {
    if ((permissionLevel ?? 0) < 2) {
      setUnauthorizedDeleteDialogOpen(true);
      return;
    }

    setPendingDelete(target);
    setDeleteError(null);
    setDeleteDialogOpen(true);
  };

  const closeDeleteDialog = () => {
    if (deleteLoading) {
      return;
    }
    setDeleteDialogOpen(false);
    setPendingDelete(null);
    setDeleteError(null);
  };

  const handleConfirmDelete = async () => {
    if (!pendingDelete) {
      closeDeleteDialog();
      return;
    }

    setDeleteLoading(true);
    setDeleteError(null);

    try {
      const endpoint = pendingDelete.kind === "annotated" ? "/api/ner/delete" : "/api/ontology/delete";
      const body: {
        regest_id: string;
        version: string;
        branch: string;
        delete_linked_annotations?: boolean;
      } = {
        regest_id: pendingDelete.regestId,
        version: pendingDelete.version,
        branch: activeBranch,
      };

      if (pendingDelete.kind === "both") {
        body.delete_linked_annotations = true;
      }

      const response = await fetchJSON<{ success?: boolean; message?: string }>(apiUrl(endpoint), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      if (response && response.success === false) {
        setDeleteError(response.message || t("common.errorUnknown"));
        return;
      }

      setDeleteDialogOpen(false);
      setPendingDelete(null);
      setDeleteError(null);
      await onDataUpdate?.({
        source: "delete",
        regestId: pendingDelete.regestId,
        version: pendingDelete.version,
        deletedKind: pendingDelete.kind,
      });
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : t("common.errorUnknown"));
    } finally {
      setDeleteLoading(false);
    }
  };

  const deleteDialogTitle = pendingDelete
    ? pendingDelete.kind === "annotated"
      ? t("drawer.deleteAnnotationTitle")
      : t("drawer.deleteOntologyTitle")
    : "";

  const deleteDialogBaseMessage = pendingDelete
    ? pendingDelete.kind === "annotated"
      ? t("drawer.deleteAnnotationMessage", { id: pendingDelete.regestId, version: pendingDelete.version })
      : t("drawer.deleteOntologyMessage", { id: pendingDelete.regestId, version: pendingDelete.version })
    : "";

  const deleteDialogMessage = deleteError
    ? `${deleteDialogBaseMessage}\n\n${deleteError}`
    : pendingDelete?.generationPlaceholder
      ? `${deleteDialogBaseMessage}\n\n${t("drawer.generationPlaceholderDeleteHint")}`
      : deleteDialogBaseMessage;


  return (
    <div className="app-shell flex h-screen overflow-hidden">
      <DrawerTopBar
        open={open}
        onOpenDrawer={() => setOpen(true)}
        appView={appView}
        onAppViewChange={onAppViewChange}
        t={t}
      />

      <div
        className={classNames(
          "app-sidebar fixed inset-y-0 left-0 z-40 flex w-[200px] transform flex-col border-r transition-transform duration-300 ease-in-out",
          open ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <DrawerSidebarControls
          activeType={activeType}
          onTypeFilterChange={(type) =>
            onApplyFilters({ type, sortBy: activeSortBy })
          }
          activeSortBy={activeSortBy}
          onSortByChange={(sortBy) =>
            onApplyFilters({ type: activeType, sortBy })
          }
          randomEnabled={Boolean(onSelectRandomRegest)}
          randomLoading={randomLoading}
          randomError={randomError}
          hasPreviousRegest={hasPreviousRegest}
          hasNextRegest={hasNextRegest}
          navigationBusy={navigationBusy}
          searchQuery={searchQuery}
          searchLoading={searchLoading || fulltextSearchLoading}
          searchError={searchError}
          onRandom={handleRandomSelection}
          onSelectPreviousRegest={handleSelectPrevious}
          onSelectNextRegest={handleSelectNext}
          useShortRegestIds={useShortRegestIds}
          onToggleShortRegestIds={setUseShortRegestIds}
          searchOntologyBoxes={searchOntologyBoxes}
          onToggleSearchOntologyBoxes={setSearchOntologyBoxes}
          scoringOption={scoringOption}
          onScoringOptionChange={setScoringOption}
          headerAnnotationLabels={headerAnnotationLabels}
          onHeaderAnnotationLabelsChange={setHeaderAnnotationLabels}
          subentryAnnotationLabels={subentryAnnotationLabels}
          onSubentryAnnotationLabelsChange={setSubentryAnnotationLabels}
          onCloseDrawer={() => setOpen(false)}
          onOpenBatchDialog={() => setBatchDialogOpen(true)}
          onOpenExportDialog={() => setExportDialogOpen(true)}
          onSearchQueryChange={setSearchQuery}
          onSearchSubmit={handleSearch}
          t={t}
        />

        <nav className="min-h-0 flex-1 overflow-y-auto px-2 pb-4">
          <RegestList
            groupedRegests={groupedRegests}
            activeType={effectiveListType ?? activeType}
            selectedId={selectedId}
            useShortRegestIds={useShortRegestIds}
            expandedRegests={expandedRegests}
            expandedOntologyVersions={expandedOntologyVersions}
            hasMore={isFulltextSearchMode ? fulltextSearchHasNext : isSearchResultMode ? false : hasMore}
            loadingMore={isFulltextSearchMode ? fulltextSearchLoadingMore : isSearchResultMode ? false : loadingMore}
            isSearchResult={isSearchResultMode}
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
            onLoadMore={
              isFulltextSearchMode
                ? () => onLoadMoreFulltextSearchResults?.(fulltextSearchQuery)
                : onLoadMore
            }
            onClearSearch={handleClearSearch}
            onRequestDelete={openDeleteDialog}
            t={t}
          />
        </nav>
      </div>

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
        {React.isValidElement(children)
          ? React.cloneElement(children, { useShortRegestIds } as any)
          : children
        }
      </main>
      <ConfirmDialog
        isOpen={deleteDialogOpen}
        title={deleteDialogTitle}
        message={deleteDialogMessage}
        confirmText={t("drawer.delete")}
        cancelText={t("common.cancel")}
        isDangerous={true}
        onConfirm={() => {
          void handleConfirmDelete();
        }}
        onCancel={closeDeleteDialog}
        isLoading={deleteLoading}
      >
        {pendingDelete?.kind === "ontology" && (
          <div className="mt-4">
            <label className="flex items-center">
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                checked={false}
                onChange={(e) =>
                  setPendingDelete((prev) =>
                    prev ? { ...prev, kind: e.target.checked ? "both" : "ontology" } : null
                  )
                }
              />
              <span className="ml-2 text-sm text-gray-700">{t("drawer.deleteWithAnnotation")}</span>
            </label>
          </div>
        )}
        {pendingDelete?.kind === "both" && (
          <div className="mt-4">
            <label className="flex items-center">
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-gray-300 text-indigo-600 focus:ring-indigo-500"
                checked={true}
                onChange={(e) =>
                  setPendingDelete((prev) =>
                    prev ? { ...prev, kind: e.target.checked ? "both" : "ontology" } : null
                  )
                }
              />
              <span className="ml-2 text-sm text-gray-700">{t("drawer.deleteWithAnnotation")}</span>
            </label>
          </div>
        )}
      </ConfirmDialog>

      {unauthorizedDeleteDialogOpen ? (
        <ModalShell
          title={t("drawer.delete")}
          onClose={() => setUnauthorizedDeleteDialogOpen(false)}
          size="md"
          bodyClassName="px-6 py-4"
          footer={
            <div className="flex justify-end gap-2">
              <AppButton
                variant="primary"
                onClick={() => setUnauthorizedDeleteDialogOpen(false)}
              >
                {t("common.close")}
              </AppButton>
            </div>
          }
        >
          <p className="app-text-muted text-sm">
            {t("backendMessages.auth.delete_not_authorized")}
          </p>
        </ModalShell>
      ) : null}
    </div>
  );
};

export default NavigationDrawer;
