import React, { useMemo, useState } from "react";
import MenuIcon from '@mui/icons-material/Menu';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import { IRegestaEntry, RegestType } from '../types/regestTypes';
import { PlusIcon, TrashIcon, ExclamationCircleIcon, ChevronDownIcon, FunnelIcon, MagnifyingGlassIcon } from '@heroicons/react/20/solid'
import Filter, {FilterSettings} from "./Filter"
import { useAuth } from "../auth/AuthContext";

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

interface NavigationDrawerProps {
  regestaList: IRegestaEntry[];
  onSelectRegesta: (regestaEntry: IRegestaEntry, fromSearch?: boolean) => void; // callback when regest is selected
  onLoadMore?: () => void;
  hasMore?: boolean;
  loadingMore?: boolean;
  currentPage?: number;
  totalPages?: number;
  activeType: RegestType; 
  activeSortBy: 'id' | 'created_at' | 'version';
  onApplyFilters: (filters: {type: RegestType, sortBy: 'id' | 'created_at' | 'version'}) => void; // callback to apply filters
  onLogout?: () => void;
  children: React.ReactNode;
}

function classNames(...classes: string[]) {
  return classes.filter(Boolean).join(' ');
}

const NavigationDrawer: React.FC<NavigationDrawerProps> = ({ 
  regestaList, 
  onSelectRegesta,
  onLoadMore,
  hasMore = false,
  loadingMore = false,
  currentPage = 1,
  totalPages = 1, 
  activeType,
  activeSortBy,
  onApplyFilters,
  onLogout,
  children }) => {
  
  const {fetchJSON} = useAuth();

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

  const[createWindowOpen, setCreateWindowOpen] = useState(false);
  const toggleCreateWindow = () => setCreateWindowOpen(!createWindowOpen);

  const[inputFields, setInputFields] = useState([{value: ''}]);
  
  const handleChange = (index: number, event: React.ChangeEvent<HTMLInputElement>) => {
    const newInputFields = [...inputFields];
    newInputFields[index].value = event.target.value;
    setInputFields(newInputFields);
  }

  const handleAddField = () => {
    setInputFields([...inputFields, { value: '' }]);
  };
  const handleRemoveField = (index: number) => {
    if (inputFields.length > 0) {
      const newInputFields = [...inputFields];
      newInputFields.splice(index, 1);
      setInputFields(newInputFields);
    }
  };

  const[formData, setFormData] = useState({
    id:"",
    full_text:"",
    header:"",
  });

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    try {
      // Prepare data to send
      const dataToSend = {
        id: formData.id,
        full_text: formData.full_text,
        header: formData.header,
        subentries: inputFields.map(field => field.value).filter(value => value.trim() !== "")
      };
      
      // Send request to backend
      const result = await fetchJSON(`/api/regests/update/${formData.id}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(dataToSend),
      });
      
      // Close the form and reset fields
      setCreateWindowOpen(false);
      setFormData({ id: "", full_text: "", header: "" });
      setInputFields([{value: ''}]);
      
      alert(`Regest ${dataToSend.id} erfolgreich erstellt!`);

    } catch (error) {
      console.error("Error creating regest:", error);
    }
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
        const versionA = parseInt(a.regesta.ontology?.version || '0');
        const versionB = parseInt(b.regesta.ontology?.version || '0');
        return versionB - versionA; // Latest version first
      });
    } else {
      versions.sort((a, b) => {
        if (a.regesta.annotation_guideline_delta && b.regesta.annotation_guideline_delta) {
          const versionA = parseInt(a.regesta.annotation_guideline_delta?.version || '0');
          const versionB = parseInt(b.regesta.annotation_guideline_delta?.version || '0');
          return versionB - versionA; // Latest version first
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
      setSearchError('Fehler beim Suchen des Regests');
    } finally {
      setSearchLoading(false);
    }
  };

  // User/Verify-States
  const [user, setUser] = useState<{ email: string; email_verified: boolean; username: string } | null>(null);
  const [resendState, setResendState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [resendMsg, setResendMsg] = useState<string | null>(null);

  React.useEffect(() => {
    (async () => {
      try {
        const me = await fetchJSON<{ id: string; username: string; email: string; email_verified: boolean }>(
          `${API_BASE}/auth/me`
        );
        setUser({ email: me.email, email_verified: me.email_verified, username: me.username });
      } catch {
        setUser(null);
      }
    })();
  }, [fetchJSON]);

  const handleResendVerification = async () => {
    if (!user) return;
    setResendState("sending");
    setResendMsg(null);
    try {
      await fetchJSON(`${API_BASE}/auth/verify-email/request`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: user.email }),
      });
      setResendState("sent");
      setResendMsg("Bestätigungs-E-Mail wurde gesendet. Bitte Posteingang prüfen.");
    } catch (e) {
      setResendState("error");
      setResendMsg("Senden fehlgeschlagen. Bitte später erneut versuchen.");
    }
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
          aria-label="open drawer"
        >
          <MenuIcon className="h-6 w-6" />
        </button>
        <h1 className="text-xl font-semibold ml-4">Regest Viewer</h1>
        <div className="ml-auto mr-4 text-sm">
          Seite {currentPage} von {totalPages} • {regestaList.length} Einträge geladen
        </div>
        {onLogout && (
          <button
            onClick={onLogout}
            className="mr-4 px-3 py-1.5 text-sm bg-red-500 hover:bg-red-600 text-white rounded-md transition-colors"
          >
            Logout
          </button>
        )}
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
        <div className="flex items-center justify-end h-16 px-4 border-b border-gray-200">
          <button 
            onClick={handleDrawerClose}
            className="p-2 rounded-md text-gray-500 hover:text-gray-900 hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <ChevronLeftIcon className="h-6 w-6" />
          </button>
        </div>
        
        <nav className="flex-1 min-h-0 px-2 py-4 overflow-y-auto">

          {/* Search Bar */}
          <div className="mb-4 px-2">
            <form onSubmit={handleSearch} className="relative">
              <div className="relative">
                <MagnifyingGlassIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Regest ID suchen..."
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
          </div>
          {/* Verify Banner */}
          {user && !user.email_verified && (
            <div className="mb-4 mx-2 rounded-md border border-amber-300 bg-amber-50 p-3">
              <div className="text-sm text-amber-800">
                Deine E-Mail ist noch nicht bestätigt ({user.email}).
              </div>
              <button
                onClick={handleResendVerification}
                disabled={resendState === "sending" || resendState === "sent"}
                className="mt-2 w-full rounded-md bg-amber-600 px-3 py-1.5 text-sm text-white hover:bg-amber-700 disabled:opacity-60"
              >
                {resendState === "sending" ? "Sende…" : resendState === "sent" ? "E-Mail gesendet" : "E-Mail erneut senden"}
              </button>
              {resendMsg && (
                <div
                  className={`mt-2 text-xs ${
                    resendState === "error" ? "text-red-600" : "text-amber-700"
                  }`}
                >
                  {resendMsg}
                </div>
              )}
            </div>
          )}
          
          {/* Filter Button */}
          <div className="mb-4 px-2">
            <button
              onClick={() => setFilterOpen(true)}
              className="w-full flex items-center justify-center gap-2 rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-700 hover:bg-gray-50"
            >
              <FunnelIcon className="h-4 w-4" />
              Filter
            </button>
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
                    <span className="truncate">Regest {originalID}</span> 
                    <div className="flex items-center">
                      {versions[0].hasConflicts && (
                        <div className="relative group inline-block mr-2">
                          <ExclamationCircleIcon 
                            className="h-5 w-5 text-amber-500"
                            aria-hidden="true"
                          />
                          <div className="absolute left-full top-1/2 -translate-y-1/2 ml-2 w-48 hidden group-hover:block bg-gray-800 text-white text-xs rounded px-2 py-1 shadow-lg z-10">
                            Regest steht in Konflikt mit anderen Regesten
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
                                      Version {version.regesta.ontology?.version || 'N/A'}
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
                                        ↳ Annotation v{annotationVersion}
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
                              Version {version.regesta.annotation_guideline_delta?.version || 'N/A'}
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
                  {loadingMore ? 'Ladevorgang...' : 'Mehr laden'}
                </button>
              </li>
            )}

            {/* Create Window Button */}
            {/* Hidden for now since we cant actually create regests 
            <li className="flex justify-center">
              <button
              type="button"
              onClick={toggleCreateWindow}
              className="rounded-full bg-indigo-600 p-2.5 text-white shadow-xs hover:bg-indigo-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
              >
              <PlusIcon aria-hidden="true" className="h-5 w-5" />
              </button>
            </li>
            */}
          </ul>
        </nav>
      </div>
      {createWindowOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-40">
          <div className="w-full max-w-md max-h-[420px] rounded-lg bg-white p-6 shadow-lg overflow-scroll">
            <h2 className="mb-4 text-lg font-semibold text-gray-800">Neues Regest hinzugügen</h2>
            <form className="space-y-4" onSubmit={handleSubmit}>
              <input
                type="text"
                name="id"
                value={formData.id}
                onChange={handleInputChange}
                inputMode="numeric"
                placeholder="Regest ID"
                required
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
              
              <input
                type="text"
                name="full_text"
                value={formData.full_text}
                onChange={handleInputChange}
                placeholder="Volltext"
                required
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
              <input
                type="text"
                name="header"
                value={formData.header}
                onChange={handleInputChange}
                placeholder="Header (optional)"
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
              
              <div className = "space-y-4">
                {inputFields.map((inputField, index) => (
                  <div key={index}
                   className="flex items-center gap-2">
                    <input
                      type="text"
                      placeholder="Subentry (optional)"
                      value={inputField.value}
                      className="flex-1 rounded-md border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                      onChange={(event) => handleChange(index, event)}
                    />
                    {inputFields.length > 0 &&(
                      <button 
                        type="button" 
                        onClick={() => handleRemoveField(index)}
                        className="p-2 text-gray-400 hover:text-gray-600 transition-colors"
                        >
                        <TrashIcon className="h-5 w-5"/>
                        </button>
                    )}
                  </div>
                ))}
                <button 
                  type="button" 
                  onClick={() => handleAddField()}
                  className="mt-2 inline-flex items-center gap-1 rounded-md bg-gray-50 px-3 py-2 text-sm font-semibold text-gray-600 shadow-sm hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2"
                  >
                  <PlusIcon className="h-5 w-5"/>
                  Neuer Subentry
                  </button>
              </div>

              <div className="flex justify-end space-x-2 pt-4">
                <button
                  type="button"
                  onClick={() => toggleCreateWindow()}
                  className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-md bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-500"
                >
                  Save
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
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