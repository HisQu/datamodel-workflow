import React, { useMemo, useState } from "react";
import MenuIcon from '@mui/icons-material/Menu';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import { IRegestaEntry, RegestType } from '../types/regestTypes';
import { ExclamationCircleIcon, ChevronDownIcon, FunnelIcon, MagnifyingGlassIcon } from '@heroicons/react/20/solid'
import Filter, {FilterSettings} from "./Filter"
import BatchE2EDialog from "./BatchE2EDialog";
import RegestExportDialog from "./RegestExportDialog";
import { useAuth } from "../auth/AuthContext";
import { compareVersionLikeDesc } from "../utils/versionSort";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname) ? "http://localhost:8000" : "";

interface NavigationDrawerProps {
  regestaList: IRegestaEntry[];
  onSelectRegesta: (regestaEntry: IRegestaEntry, fromSearch?: boolean) => void; // callback when regest is selected
  onSelectRandomRegest?: () => Promise<void>;
  onLoadMore?: () => void;
  hasMore?: boolean;
  loadingMore?: boolean;
  currentPage?: number;
  totalPages?: number;
  activeType: RegestType; 
  activeSortBy: 'id' | 'created_at' | 'version';
  onApplyFilters: (filters: {type: RegestType, sortBy: 'id' | 'created_at' | 'version'}) => void; // callback to apply filters
  onLogout?: () => void;
  onDataUpdate?: () => Promise<void>;
  children: React.ReactNode;
}

function classNames(...classes: string[]) {
  return classes.filter(Boolean).join(' ');
}

const NavigationDrawer: React.FC<NavigationDrawerProps> = ({ 
  regestaList, 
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
  onLogout,
  onDataUpdate,
  children }) => {
  
  const {fetchJSON} = useAuth();
  const { t, i18n } = useTranslation();

  // use localstorage to store drawerstate on reloads
  const [open, setOpen] = React.useState(() => {
    const saved = localStorage.getItem('drawerOpen');
    return saved ? JSON.parse(saved) : false;
  });
  const [selectedId, setSelectedId] = React.useState<string | null>(null);
  
  React.useEffect(() => {
    localStorage.setItem('drawerOpen', JSON.stringify(open));
  }, [open]);

  const handleDrawerOpen = () => setOpen(true);
  const handleDrawerClose = () => setOpen(false);

  const handleRegestaClick = (regestaEntry: IRegestaEntry) => {
    const originalID = regestaEntry.id.split('_')[0]
    setSelectedId(originalID);
    onSelectRegesta(regestaEntry);
  };

  // Group regests by their id
  const groupedRegests = useMemo(() => {
    const groups = new Map<string, IRegestaEntry[]>();
    
    regestaList.forEach(regest => {
    const regestType = regest.type;

    if (activeType === regestType) {
      const original_id = regest.id.split('_')[0];
      if (!groups.has(original_id)) {
        groups.set(original_id, []);
        }
        groups.get(original_id)!.push(regest);
      }
    });

    // Sort versions within each group
    groups.forEach(versions => {
    if (activeType === 'ontology') {

      console.log(`Ontology versions:`, versions.map(v => ({
        id: v.id,
        version: v.regesta.ontology?.version,
        annotation_versions: v.regesta.ontology?.annotation_versions
      })));

      versions.sort((a, b) => {
        return compareVersionLikeDesc(
          a.regesta.ontology?.version || "",
          b.regesta.ontology?.version || ""
        );
      });
    } else {
      versions.sort((a, b) => {
        if (a.regesta.annotation_guideline_delta && b.regesta.annotation_guideline_delta) {
          return compareVersionLikeDesc(
            a.regesta.annotation_guideline_delta?.version || "",
            b.regesta.annotation_guideline_delta?.version || ""
          );
        }
        return 0;
      });
    }
  });

    return groups;
  }, [regestaList, activeType]);

  const [expandedRegests, setExpandedRegests] = useState<Set<string>>(new Set());
  const [expandedOntologyVersions, setExpandedOntologyVersions] = useState<Set<string>>(new Set());

  const toggleExpanded = (regestId: string) => {
    setExpandedRegests(prev => {
      const next = new Set(prev);
      if (next.has(regestId)) {
        next.delete(regestId);
      } else {
        next.add(regestId);
      }
      return next;
    });
  };

  const toggleOntologyVersionExpanded = (ontologyVersionKey: string) => {
    setExpandedOntologyVersions(prev => {
      const next = new Set(prev);
      if (next.has(ontologyVersionKey)) {
        next.delete(ontologyVersionKey);
      } else {
        next.add(ontologyVersionKey);
      }
      return next;
    });
  };

  const handleAnnotationClick = async (originalId: string, ontologyVersion: string, annotationVersion: string) => {
    // Create a temporary entry to trigger the selection
    const tempEntry: IRegestaEntry = {
      id: `${originalId}_ont_${ontologyVersion}_ann_${annotationVersion}`,
      type: 'ontology',
      regesta: {
        full_text: 'Loading...',
        header: { text: 'Loading', entities: [] },
        subentries: {},
        regest_type: 'ontology',
        ontology: {
          version: ontologyVersion,
          explanation: 'Loading...',
          tbox: 'Loading...',
          abox: 'Loading...',
          annotation_versions: []
        }
      }
    };

    const apiURL = `${API_BASE}/api/regest/${originalId}/${ontologyVersion}/${annotationVersion}?regest_type=ontology`;
    
    console.log(`Loading ontology + annotation data from: ${apiURL}`);
    try {
      const data = await fetchJSON(apiURL);
      const fullRegestaEntry: IRegestaEntry = {
        ...tempEntry,
        regesta: {
          ...data.data,
          regest_type: data.type,
          competency_questions: data.data.competency_questions || []
        }
      };
      setSelectedId(originalId);
      onSelectRegesta(fullRegestaEntry, true);
      
    } catch (err) {
      console.error('Error loading ontology + annotation data:', err);
      // Fallback to showing temp entry
      setSelectedId(originalId);
      onSelectRegesta(tempEntry, true);
    }
  };

  const [filterOpen, setFilterOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [randomLoading, setRandomLoading] = useState(false);
  const [randomError, setRandomError] = useState<string | null>(null);
  const [batchDialogOpen, setBatchDialogOpen] = useState(false);
  const [exportDialogOpen, setExportDialogOpen] = useState(false);

  const handleRandomSelection = async () => {
    if (!onSelectRandomRegest || randomLoading) return;
    setRandomLoading(true);
    setRandomError(null);
    try {
      await onSelectRandomRegest();
    } catch (err) {
      console.error("Error selecting random regest:", err);
      setRandomError(t("drawer.randomFailed"));
    } finally {
      setRandomLoading(false);
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!searchQuery.trim()) return;
    
    setSearchLoading(true);
    setSearchError(null);
    
    try {
      const request = `${API_BASE}/api/regest/${searchQuery.trim()}?regest_type=${activeType}`
      const data = await fetchJSON(request);
      if (data.success) {
        // Create a full regest entry from search result
        const searchResult: IRegestaEntry = {
          id: searchQuery.trim(),
          type: data.type as RegestType,
          regesta: {
            ...data.data,
            regest_type: data.type,
            competency_questions: data.data.competency_questions || []
          },
          hasConflicts: false // We don't have conflict info for search results
        };
        
        // Select the found regest
        setSelectedId(searchResult.id);
        onSelectRegesta(searchResult, true);
        
        // Clear search
        setSearchQuery('');
        setSearchError(null);
      }
    } catch (err) {
      console.error('Error searching regest:', err);
      setSearchError(t("drawer.searchFailed"));
    } finally {
      setSearchLoading(false);
    }
  };

  const handleLanguageChange = async (
    event: React.ChangeEvent<HTMLSelectElement>
  ) => {
    const nextLanguage = event.target.value;
    if (nextLanguage !== "de" && nextLanguage !== "en") {
      return;
    }
    await i18n.changeLanguage(nextLanguage);
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* AppBar */}
      <header 
        className={`
          fixed top-0 z-50
          flex items-center h-16 
          bg-blue-600 text-white
          transition-all duration-300 ease-in-out
          right-0 ${open ? 'left-[200px]' : 'left-0'}
        `}
      >
        <button
          onClick={handleDrawerOpen}
          className={classNames(
            'p-2 ml-4 rounded-md',
            'hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-white',
            open ? 'hidden' : 'block'
          )}
          aria-label={t("drawer.openAria")}
        >
          <MenuIcon className="h-6 w-6" />
        </button>
        <h1 className="text-xl font-semibold ml-4">{t("app.title")}</h1>
        <div className="ml-auto mr-4 text-sm">
          {t("app.pageInfo", {
            currentPage,
            totalPages,
            count: regestaList.length,
          })}
        </div>
        <label className="mr-2 flex items-center gap-2 rounded-md bg-white/20 px-2 py-1.5 text-sm">
          <span className="hidden sm:inline">{t("app.language")}</span>
          <select
            value={i18n.resolvedLanguage?.startsWith("en") ? "en" : "de"}
            onChange={handleLanguageChange}
            className="rounded bg-transparent text-white focus:outline-none"
            aria-label={t("app.language")}
          >
            <option value="de" className="text-gray-900">
              {t("app.german")}
            </option>
            <option value="en" className="text-gray-900">
              {t("app.english")}
            </option>
          </select>
        </label>
        <a
          href="/profile"
          className="mr-2 rounded-md bg-white/20 px-3 py-1.5 text-sm hover:bg-white/30"
        >
          {t("app.profile")}
        </a>
      </header>

      {/* Drawer */}
      <div 
        className={classNames(
          'fixed inset-y-0 left-0 z-40',
          'w-[200px] bg-white border-r border-gray-200',
          'transform transition-transform duration-300 ease-in-out flex flex-col',
          open ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="flex items-center justify-between h-16 px-3 border-b border-gray-200">
          <button
            onClick={handleRandomSelection}
            disabled={!onSelectRandomRegest || randomLoading}
            className={classNames(
              "rounded-md border px-3 py-1.5 text-xs font-semibold transition-colors",
              !onSelectRandomRegest || randomLoading
                ? "border-gray-200 bg-gray-100 text-gray-400 cursor-not-allowed"
                : "border-gray-300 bg-gray-50 text-gray-700 hover:bg-gray-100"
            )}
            title={t("drawer.randomTitle")}
          >
            {randomLoading ? t("common.loading") : t("drawer.random")}
          </button>
          <button 
            onClick={handleDrawerClose}
            className="p-2 rounded-md text-gray-500 hover:text-gray-900 hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <ChevronLeftIcon className="h-6 w-6" />
          </button>
        </div>

        <div className="border-b border-gray-200 px-2 py-3">
          <p className="mb-2 px-2 text-[11px] font-semibold uppercase tracking-wide text-gray-500">
            {t("drawer.processActions")}
          </p>
          <button
            onClick={() => setBatchDialogOpen(true)}
            className="w-full rounded-md border border-blue-300 bg-blue-50 px-3 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-100"
          >
            {t("drawer.batch")}
          </button>
          <button
            onClick={() => setExportDialogOpen(true)}
            className="mt-2 w-full rounded-md border border-gray-300 bg-gray-50 px-3 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-100"
          >
            {t("drawer.export")}
          </button>
        </div>
        
        <nav className="flex-1 min-h-0 px-2 py-4 overflow-y-auto">
          <div className="mb-4 px-2">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-gray-500">
              {t("drawer.navigation")}
            </p>
            <button
              onClick={() => setFilterOpen(true)}
              className="mb-2 w-full flex items-center justify-center gap-2 rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-700 hover:bg-gray-50"
            >
              <FunnelIcon className="h-4 w-4" />
              {t("drawer.filter")}
            </button>
            <form onSubmit={handleSearch} className="relative">
              <div className="relative">
                <MagnifyingGlassIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder={t("drawer.searchPlaceholder")}
                  className="w-full rounded-md border border-gray-300 pl-9 pr-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                  disabled={searchLoading}
                />
                {searchLoading && (
                  <div className="absolute right-3 top-1/2 -translate-y-1/2">
                    <svg className="h-4 w-4 animate-spin text-gray-400" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                    </svg>
                  </div>
                )}
              </div>
            </form>
            {searchError && (
              <p className="mt-1 text-xs text-red-600">{searchError}</p>
            )}
            {randomError && (
              <p className="mt-1 text-xs text-red-600">{randomError}</p>
            )}
          </div>

          <ul className="space-y-1">
            {Array.from(groupedRegests.entries()).map(([originalID, versions]) => (
              <li key={originalID}>
                <div className="space-y-0.5">
                  <div className="flex items-center">
                    {/* Main regest button (latest version) */}
                    <button
                      onClick={() => handleRegestaClick(versions[0])}
                      className={classNames(
                        selectedId === originalID
                          ? 'bg-blue-50 text-blue-600'
                          : 'text-gray-700 hover:bg-gray-50 hover:text-blue-600',
                        'group flex w-full items-center justify-between rounded-md px-3 py-2',
                        'text-sm font-semibold transition-colors duration-150 ease-in-out'
                      )}
                    >
                    <span className="truncate">{t("drawer.regestLabel", { id: originalID })}</span> 
                    <div className="flex items-center">
                      {versions[0].hasConflicts && (
                        <div className="relative group inline-block mr-2">
                          <ExclamationCircleIcon 
                            className="h-5 w-5 text-amber-500"
                            aria-hidden="true"
                          />
                          <div className="absolute left-full top-1/2 -translate-y-1/2 ml-2 w-48 hidden group-hover:block bg-gray-800 text-white text-xs rounded px-2 py-1 shadow-lg z-10">
                            {t("drawer.regestConflict")}
                          </div>
                        </div>
                      )}
                    </div>
                    </button>
                    {(versions.length > 1 || 
                      (activeType === 'ontology' && versions.length === 1 &&
                       versions[0].regesta.ontology?.annotation_versions &&
                       versions[0].regesta.ontology.annotation_versions.length > 1)
                     ) && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleExpanded(originalID);
                        }}
                        className="text-gray-400 hover:text-gray-600"
                      >
                        <ChevronDownIcon
                          className={`h-5 w-5 transform transition-transform ${
                            expandedRegests.has(originalID) ? 'rotate-180' : ''
                          }`}
                        />
                      </button>
                    )}
                  </div>

                  {/* Version list for ontologies */}
                  {expandedRegests.has(originalID) && (
                    versions.length > 1 ||
                    (activeType === 'ontology' && versions.length === 1 &&
                    versions[0].regesta.ontology?.annotation_versions &&
                    versions[0].regesta.ontology.annotation_versions.length >1 )
                    ) && (
                    console.log("Expanded versions for:", originalID),
                    <div className="ml-4 space-y-1 border-l-2 border-gray-100 pl-2">
                      {activeType === 'ontology' ? (
                        // Ontology versions with sub-annotations
                        versions.map((version, idx) => {
                          const ontologyVersionKey = `${originalID}-ont-${version.regesta.ontology?.version}`;
                          const hasAnnotations = version.regesta.ontology?.annotation_versions && 
                                                version.regesta.ontology.annotation_versions.length > 0;
                          
                          return (
                            <div key={`${originalID}-ont-${version.regesta.ontology?.version || idx}`} className="space-y-1">
                              {/* Ontology Version Button */}
                              {versions.length > 1 && (
                                <div className="flex items-center">
                                  <button
                                    onClick={() => handleRegestaClick(version)}
                                    className={classNames(
                                      'group flex flex-1 items-center rounded-md px-3 py-1.5',
                                      'text-sm text-gray-500 hover:bg-gray-50 hover:text-gray-700',
                                      selectedId === version.id ? 'bg-blue-50 text-blue-600' : ''
                                    )}
                                  >
                                    <span className="truncate">
                                      {t("drawer.versionLabel", {
                                        version: version.regesta.ontology?.version || t("drawer.na"),
                                      })}
                                    </span>
                                  </button>
                                  
                                  {/* Dropdown arrow for annotation versions */}
                                  {hasAnnotations && (
                                    <button
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        toggleOntologyVersionExpanded(ontologyVersionKey);
                                      }}
                                      className="text-gray-400 hover:text-gray-600 p-1"
                                    >
                                      <ChevronDownIcon
                                        className={`h-4 w-4 transform transition-transform ${
                                          expandedOntologyVersions.has(ontologyVersionKey) ? 'rotate-180' : ''
                                        }`}
                                      />
                                    </button>
                                  )}
                                </div>
                              )}
                                
                              {/* Annotation Versions Sub-dropdown */}
                              {hasAnnotations && (
                                versions.length === 1 || expandedOntologyVersions.has(ontologyVersionKey)
                              ) && (
                                <div className={classNames(
                                  "space-y-0.5 border-l border-gray-200 pl-2",
                                  versions.length === 1 ? "" : "ml-4"
                                )}>
                                  {version.regesta.ontology!.annotation_versions!.map((annotationVersion, annIdx) => (
                                    <button
                                      key={`${ontologyVersionKey}-ann-${annotationVersion}`}
                                      onClick={() => handleAnnotationClick(originalID, version.regesta.ontology!.version, annotationVersion)}
                                      className={classNames(
                                        'group flex w-full items-center rounded-md px-2 py-1',
                                        'text-xs text-gray-400 hover:bg-gray-50 hover:text-gray-600'
                                      )}
                                    >
                                      <span className="truncate">
                                        {t("drawer.annotationVersionLabel", { version: annotationVersion })}
                                      </span>
                                    </button>
                                  ))}
                                </div>
                              )}
                            </div>
                          );
                        })
                      ): (
                        versions.map((version, idx) => (
                          <button
                            key={`${originalID}-${version.regesta.annotation_guideline_delta?.version || 'N/A'}`}
                            onClick={() => handleRegestaClick(version)}
                            className={classNames(
                              'group flex w-full items-center rounded-md px-3 py-1.5',
                              'text-sm text-gray-500 hover:bg-gray-50 hover:text-gray-700',
                              selectedId === version.id ? 'bg-blue-50 text-blue-600' : ''
                            )}
                          >
                            <span className="truncate">
                              {t("drawer.versionLabel", {
                                version:
                                  version.regesta.annotation_guideline_delta?.version || t("drawer.na"),
                              })}
                            </span>
                          </button>
                        ))
                      )}
                    </div>
                  )}
                </div>
              </li>
            ))}
            {/* Load More Button */}
            {hasMore && (
              <li className="flex justify-center pt-4">
                <button
                  onClick={onLoadMore}
                  disabled={loadingMore}
                  className="px-4 py-2 text-sm bg-blue-50 text-blue-600 rounded-md hover:bg-blue-100 disabled:opacity-50"
                >
                  {loadingMore ? t("drawer.loadingMore") : t("drawer.loadMore")}
                </button>
              </li>
            )}
          </ul>
        </nav>
      </div>
      {/* Filter Component */}
          <Filter
            isOpen={filterOpen}
            onClose={() => setFilterOpen(false)}
            currentTypes={activeType}
            currentSortBy={activeSortBy}
            onApplyFilters={(filters: FilterSettings) => {
              console.log('Applied filters:', filters); // Debug
              onApplyFilters(filters);
              setFilterOpen(false);
            }}
        />
      <BatchE2EDialog
        isOpen={batchDialogOpen}
        onClose={() => setBatchDialogOpen(false)}
        onDataUpdate={onDataUpdate}
      />
      <RegestExportDialog
        isOpen={exportDialogOpen}
        onClose={() => setExportDialogOpen(false)}
      />

      {/* Main Content */}
      <main 
        className={classNames(
          'flex-1 overflow-auto',
          'transition-all duration-300 ease-in-out',
          'pt-16 px-6',
          open ? 'ml-[240px]' : 'ml-0'
        )}
      >
        {children}
      </main>
    </div>
  );
}

export default NavigationDrawer;
