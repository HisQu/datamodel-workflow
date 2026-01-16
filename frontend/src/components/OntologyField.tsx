import React, {useState, useEffect, useCallback} from "react";
import { IOntology } from "../types/regestTypes";
import { ChevronDownIcon, TrashIcon } from "@heroicons/react/24/outline";
import { XMarkIcon } from '@heroicons/react/24/outline';
import { calculateNextVersion, formatVersionWithoutPrefix } from "../utils/versionUtils";
import VersionBumpDialog from "./VersionBump";
import { useAuth } from "../auth/AuthContext";
import OntologyGenerationDialog from "./OntologyGenerationDialog";
import OntologyReviewDialog from "./OntologyReviewDialog";

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

interface OntologyFieldProps {
  ontology?: IOntology;
  regestId?: string;
  annotationVersion?: string;
  onDataUpdate?: () => Promise<void>;
}

interface GitHubTag{
  name: string;
  commit: string;
}

const OntologyField: React.FC<OntologyFieldProps> = ({ 
  ontology, 
  regestId, 
  annotationVersion,
  onDataUpdate
 }) => {
  
  const { fetchJSON } = useAuth();

  const [expandedSection, setExpandedSection] = useState(false);
  const toggleBoxes = () => setExpandedSection(!expandedSection);

  const [showExplanation, setShowExplanation] = useState(false);
  const toggleExplanation = () => setShowExplanation(!showExplanation);

  const ontologyDropdownRef = React.useRef<HTMLDivElement>(null);
  const [ontologyDropdownOpen, setOntologyDropdownOpen] = useState(false);
  const [ontologyDialogOpen, setOntologyDialogOpen] = useState(false);
  const [versionBumpDialogOpen, setVersionBumpDialogOpen] = useState(false);

  // State for file contents
  const [ttlContent, setTtlContent] = useState('');
  const [omnContent, setOmnContent] = useState('');
  const [ttlFile, setTtlFile] = useState<File | null>(null);
  const [omnFile, setOmnFile] = useState<File | null>(null);

  // Version tracking
  const [latestOntologyVersion, setLatestOntologyVersion] = useState('');
  const [isLoadingVersion, setIsLoadingVersion] = useState(false);

  // Ontologyversions
  const [ontologyVersions, setOntologyVersions] = useState<GitHubTag[]>([]);
  const [selectedOntologyTag, setSelectedOntologyTag] = useState<string>("");
  const [ontologyVersionsLoading, setOntologyVersionsLoading] = useState(false);
  const [ontologyVersionsError, setOntologyVersionsError] = useState<string | null>(null);
  
  const [ontologyFullViewOpen, setOntologyFullViewOpen] = useState(false);
  const [ontologyFileContent, setOntologyFileContent] = useState<{
    ttl_raw?: string;
    omn_raw?: string;
    ttl_processed?: string;
    omn_processed?: string;
  } | null>(null);

  const [generationDialogOpen, setGenerationDialogOpen] = useState(false);
  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [generatedOntologyData, setGeneratedOntologyData] = useState<any>(null);
  const [generatedVersion, setGeneratedVersion] = useState<string>("");

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (ontologyDropdownRef.current && !ontologyDropdownRef.current.contains(event.target as Node)) {
        setOntologyDropdownOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  // fetch ontology versions on mount
  useEffect(() => {
  const fetchOntologyVersions = async () => {
    try {
      const data = await fetchJSON(`${API_BASE}/api/github_ontology/tags`);
      if (data.success) {
        setOntologyVersions(data.tags);
        
        if (data.tags.length > 0) {
          const currentVersion = "v" + ontology?.version?.toString();
          const matchingTag = data.tags.find((tag: { name: string }) => tag.name === currentVersion);
          
          if (matchingTag) {
            setSelectedOntologyTag(matchingTag.name);
          } else {
            setSelectedOntologyTag(data.tags[0].name);
          }
        }
      } else {
        throw new Error(data.error || 'Failed to fetch ontology versions');
      }
    } catch (err) {
      setOntologyVersionsError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setOntologyVersionsLoading(false);
    }
  };

  fetchOntologyVersions();
  } , [ontology?.version, fetchJSON]);

  // fetch ontology files
  const fetchOntologyFiles = useCallback(async (tag: string) => {
  try {
    const data = await fetchJSON(`${API_BASE}/api/github_ontology/files/${tag}`);
    if (data.success) {
      const files: { ttl_raw?: string; omn_raw?: string; ttl_processed?: string; omn_processed?: string } = {};
      
      if (data.files.ttl_raw?.content) files.ttl_raw = data.files.ttl_raw.content;
      if (data.files.omn_raw?.content) files.omn_raw = data.files.omn_raw.content;
      if (data.files.ttl_processed?.content) files.ttl_processed = data.files.ttl_processed.content;
      if (data.files.omn_processed?.content) files.omn_processed = data.files.omn_processed.content;
      
      setOntologyFileContent(files);
    } else {
      throw new Error(data.error || 'Failed to fetch ontology files');
    }
    } catch (err) {
    console.error("Error fetching ontology files:", err);
    setOntologyFileContent(null);
    }
  }, [fetchJSON]);

  // fetch files when dialog opens or tag changes
  useEffect(() => {
  if (ontologyFullViewOpen && selectedOntologyTag) {
    fetchOntologyFiles(selectedOntologyTag);
    }
  }, [ontologyFullViewOpen, selectedOntologyTag, fetchOntologyFiles]);

  const handleOpenOntologyFullView = () => {
    setOntologyFullViewOpen(true);
    setOntologyDropdownOpen(false);
  };

  const handleCloseOntologyFullView = () => {
    setOntologyFullViewOpen(false);
  };

  const handleOpenOntologyDialog = () => {
    setOntologyDialogOpen(true);
    setOntologyDropdownOpen(false);
  };

  const handleCloseOntologyDialog = () => {
    setOntologyDialogOpen(false);
    // Clear local file contents when closing
    setTtlContent('');
    setOmnContent('');
    setTtlFile(null);
    setOmnFile(null);
  };

  const fetchLatestOntologyVersion = async () => {
    setIsLoadingVersion(true);
    try {
      const response = await fetch(`${API_BASE}/api/github_ontology/tags`);
      const result = await response.json();

      if (result.success && result.tags && result.tags.length > 0) {
        // tags in github are i.e. v1.1.0
        setLatestOntologyVersion(result.tags[0].name.replace(/^v/, ''));
      }
    }
      catch (error) {
        console.error('Error fetching latest ontology version:', error);
        setLatestOntologyVersion('0.0.0');
      } finally {
        setIsLoadingVersion(false);
      }
  }

  const handlePushToGithub = async () => {
    await fetchLatestOntologyVersion();
    setVersionBumpDialogOpen(true);
  }

  const handleVersionBumpSubmit = async (versionType: 'major' | 'minor' | 'patch', commitMessage: string) => {
    if (!ttlFile || !omnFile) {
      console.error('Both files are required');
      return;
    }

    try {
      const nextVersion = formatVersionWithoutPrefix(calculateNextVersion(latestOntologyVersion, versionType));
      const prefix = `[${versionType.toUpperCase()}] `;

      const response = await fetch(`${API_BASE}/api/github_ontology/upload`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          ttl_content: ttlContent,
          omn_content: omnContent,
          version: nextVersion,
          changelog_entry: commitMessage,
          commit_prefix: prefix,
        }),
      });

      const result = await response.json();
      
      if (result.success) {
        console.log('Files uploaded successfully:', result);
        // Clear local files after successful upload
        setTtlFile(null);
        setOmnFile(null);
        setTtlContent('');
        setOmnContent('');
        setVersionBumpDialogOpen(false);
        handleCloseOntologyDialog();
        // TODO: Show success message to user
      } else {
        throw new Error(result.error || 'Upload failed');
      }
    } catch (error) {
      console.error('Error uploading to GitHub:', error);
      // TODO: Show error message to user
    }
  };

  const handleCloseVersionBumpDialog = () => {
    setVersionBumpDialogOpen(false);
  }

  const handleOmnFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      setOmnFile(file);
      const reader = new FileReader();
      reader.onload = (e) => {
        const content = e.target?.result as string;
        setOmnContent(content);
      };
      reader.readAsText(file);
    }
  };

  const handleTtlFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      setTtlFile(file);
      const reader = new FileReader();
      reader.onload = (e) => {
        const content = e.target?.result as string;
        setTtlContent(content);
      };
      reader.readAsText(file);
    }
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  };

  const handleTtlDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    
    const file = e.dataTransfer.files?.[0];
    if (file && file.name.endsWith('.ttl')) {
      setTtlFile(file);
      const reader = new FileReader();
      reader.onload = (evt) => {
        const content = evt.target?.result as string;
        setTtlContent(content);
      };
      reader.readAsText(file);
    }
  };

  const handleOmnDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    
    const file = e.dataTransfer.files?.[0];
    if (file && (file.name.endsWith('.omn') || file.name.endsWith('.owl'))) {
      setOmnFile(file);
      const reader = new FileReader();
      reader.onload = (evt) => {
        const content = evt.target?.result as string;
        setOmnContent(content);
      };
      reader.readAsText(file);
    }
  };

  const removeFile = (fileType: 'ttl' | 'omn') => {
    if (fileType === 'ttl') {
      setTtlFile(null);
      setTtlContent('');
    } else {
      setOmnFile(null);
      setOmnContent('');
    }
  };

  const handleGenerationSuccess = (data: any, version: string) => {
    setGeneratedOntologyData(data); 
    setGeneratedVersion(version);
    setReviewDialogOpen(true);
  }

  const handleRetryGeneration = () => {
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setGenerationDialogOpen(true);
  }

  const [tboxWidth, setTboxWidth] = useState(50);
  const containerRef = React.useRef<HTMLDivElement>(null);
  const isDraggingRef = React.useRef(false);
  const [isDragging, setIsDragging] = useState(false);

  const handleMouseDown = (e: React.MouseEvent) => {
    e.preventDefault();          // avoids text selection
    setIsDragging(true);
  };

  const handleMouseUp = () => {
    isDraggingRef.current = false;
  };

  useEffect(() => {
    if (!isDragging) return;

    const handleMouseMove = (e: MouseEvent) => {
      const container = containerRef.current;
      if (!container) return;

      const rect = container.getBoundingClientRect();
      const newWidth = ((e.clientX - rect.left) / rect.width) * 100;

      // constrain between 20% and 80%
      setTboxWidth(Math.min(80, Math.max(20, newWidth)));
    };

    const handleMouseUp = () => setIsDragging(false);

    document.addEventListener("mousemove", handleMouseMove);
    document.addEventListener("mouseup", handleMouseUp);

    return () => {
      document.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseup", handleMouseUp);
    };
  }, [isDragging])

  return (
    <div>
      <div className="px-4 sm:px-0 flex justify-between items-center">
        <h3 className="text-base font-semibold text-gray-900">
          Ontologie
          {ontology?.version && (
            <span className="ml-2 text-sm text-gray-500 font-normal">
              v{ontology.version}
            </span>
          )}
        </h3>
        
        {/* Creation Date */}
        {ontology?.date && (
          <span className="text-sm text-gray-500">
            Erstellt am: {new Date(ontology.date).toLocaleDateString('de-DE')}
          </span>
        )}
        
        {/* Action Bar */}
        <div className="flex space-x-2">
          {regestId && annotationVersion && (
            <button
              type="button"
              onClick={() => setGenerationDialogOpen(true)}
              className="inline-flex items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              Erzeugen
            </button>
          )}
          {/* Ontology Button/Dropdown */}
          <div className="relative" ref={ontologyDropdownRef}>
            <button
              type="button"
              onClick={() => setOntologyDropdownOpen(!ontologyDropdownOpen)}
              className="inline-flex items-center px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
            >
              Versionierung
              <ChevronDownIcon className={`ml-2 h-4 w-4 transition-transform ${ontologyDropdownOpen ? 'rotate-180' : ''}`} />
            </button>
            
            {ontologyDropdownOpen && (
              <div className="absolute right-0 mt-2 w-80 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 z-10 border border-gray-200">
                <div className="py-3 px-4 bg-gradient-to-b from-gray-50 to-white">
                  {ontology?.version ? (
                    <p className="text-sm text-gray-700 mb-2">
                      Version: <span className="font-medium">{ontology.version}</span>
                    </p>
                  ) : (
                    <p className="text-sm text-gray-400 mb-2">
                      Noch keine Version vorhanden. Vollansicht liefert die verfügbaren Versionen.
                    </p>
                  )}
                  <div className="mt-2 space-y-2">
                    <button
                      type="button"
                      onClick={handleOpenOntologyDialog}
                      className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                    >
                      Import
                    </button>
                    <button
                      type="button"
                      onClick={handleOpenOntologyFullView}
                      className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                    >
                      Vollansicht
                    </button>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Show TBOX/ABOX only if ontology exists */}
      {ontology && ontology.tbox && ontology.tbox.length > 1 && (
        <div className="mt-6 border-t border-gray-100">
          <div className="flex h-full gap-2 p-4" ref={containerRef}>
            {/* TBOX Column */}
            <div className="text-sm text-gray-700 flex flex-col" style={{ width: `${tboxWidth}%` }}>
              <div className="font-medium mb-2">TBOX (Schema)</div>
              {expandedSection ? (
                <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 overflow-y-auto">
                  {ontology.tbox}
                </div>
              ) : (
                <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 h-[300px] overflow-y-auto">
                  {ontology.tbox}
                </div>
              )}
              <div>
                <button
                  onClick={() => toggleBoxes()}
                  className="mt-2 text-sm text-blue-600 hover:text-blue-800 transition-colors"
                >
                  {expandedSection ? ('Weniger anzeigen') : ('Mehr anzeigen')}
                </button>
              </div>
              <div>
                <button
                  onClick={() => toggleExplanation()}
                  className="text-sm font-medium text-blue-600 hover:text-blue-800 transition-colors"
                >
                  {showExplanation ? 'Reasoning ausblenden' : 'Reasoning anzeigen'}
                </button>
              </div>
            </div>

            {/* Divider */}
            <div
              onMouseDown={handleMouseDown}
              className="w-1 bg-gray-300 hover:bg-blue-500 cursor-col-resize transition-colors flex-shrink-0 select-none"
            />

            {/* ABOX Column */}
            <div className="text-sm text-gray-700 flex flex-col" style={{ width: `${100 - tboxWidth}%` }}>
              <div className="font-medium mb-2">ABOX (Instances)</div>
              {expandedSection ? (
                <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 overflow-y-auto">
                  {ontology.abox}
                </div>
              ) : (
                <div className="font-mono whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 h-[300px] overflow-y-auto">
                  {ontology.abox}
                </div>
              )}
            </div>
          </div>
          <div>
            {showExplanation && (
              <div className="px-4 py-3 border-b border-gray-200 bg-gray-50">
                <div className="text-sm font-medium text-gray-700 mb-1">Modeling Decisions & Reasoning:</div>
                <div className="text-sm text-gray-600 whitespace-pre-wrap">
                  {ontology.explanation}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Ontology Import Dialog */}
      {ontologyDialogOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="w-full max-w-2xl flex flex-col rounded-lg bg-white shadow-lg">
            {/* Dialog Header */}
            <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
              <h2 className="text-lg font-semibold text-gray-800">
                Ontologie Import
              </h2>
              <button
                onClick={handleCloseOntologyDialog}
                className="rounded-md p-2 text-gray-400 hover:text-gray-500"
              >
                <XMarkIcon className="h-6 w-6" />
              </button>
            </div>

            {/* Dialog Content */}
            <div className="flex-1 overflow-y-auto px-6 py-4 space-y-6">
              {/* TTL File Upload */}
              <div>
                <label className="block text-sm font-medium text-gray-900 mb-2">
                  TTL Datei
                </label>
                {!ttlFile ? (
                  <div 
                    className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center hover:border-gray-400 transition-colors cursor-pointer"
                    onDragOver={handleDragOver}
                    onDrop={handleTtlDrop}
                    onClick={() => document.getElementById('ttl-file-input')?.click()}
                  >
                    <input
                      id="ttl-file-input"
                      type="file"
                      accept=".ttl"
                      onChange={handleTtlFileChange}
                      className="hidden"
                    />
                    <p className="text-sm text-gray-600">
                      Klicken oder TTL-Datei hier ablegen
                    </p>
                    <p className="text-xs text-gray-500 mt-1">
                      .ttl Format
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between bg-green-50 p-3 rounded border border-green-200">
                      <span className="text-sm text-green-700 font-medium">✓ {ttlFile.name}</span>
                      <button
                        onClick={() => removeFile('ttl')}
                        className="text-gray-400 hover:text-red-600 transition-colors"
                        title="Remove file"
                      >
                        <TrashIcon className="h-4 w-4" />
                      </button>
                    </div>
                    <div>
                      <p className="text-xs font-medium text-gray-700 mb-1">Vorschau:</p>
                      <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 max-h-40 overflow-y-auto">
                        {ttlContent}
                      </div>
                    </div>
                  </div>
                )}
              </div>
              
              {/* OMN File Upload */}
              <div>
                <label className="block text-sm font-medium text-gray-900 mb-2">
                  OMN Datei
                </label>
                {!omnFile ? (
                  <div 
                    className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center hover:border-gray-400 transition-colors cursor-pointer"
                    onDragOver={handleDragOver}
                    onDrop={handleOmnDrop}
                    onClick={() => document.getElementById('omn-file-input')?.click()}
                  >
                    <input
                      id="omn-file-input"
                      type="file"
                      accept=".omn,.owl"
                      onChange={handleOmnFileChange}
                      className="hidden"
                    />
                    <p className="text-sm text-gray-600">
                      Klicken oder OMN-Datei hier ablegen
                    </p>
                    <p className="text-xs text-gray-500 mt-1">
                      .omn oder .owl Format
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between bg-green-50 p-3 rounded border border-green-200">
                      <span className="text-sm text-green-700 font-medium">✓ {omnFile.name}</span>
                      <button
                        onClick={() => removeFile('omn')}
                        className="text-gray-400 hover:text-red-600 transition-colors"
                        title="Remove file"
                      >
                        <TrashIcon className="h-4 w-4" />
                      </button>
                    </div>
                    <div>
                      <p className="text-xs font-medium text-gray-700 mb-1">Vorschau:</p>
                      <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 max-h-40 overflow-y-auto">
                        {omnContent}
                      </div>
                    </div>
                  </div>
                )}
              </div>
              
              <div className="pt-2">
                <p className="text-xs text-gray-500">
                  Hinweis: Die Dateien werden verarbeitet und im GitHub Repository gespeichert.
                </p>
              </div>
            </div>

            {/* Dialog Footer */}
            <div className="flex justify-end space-x-2 border-t border-gray-200 px-6 py-4">
              <button
                onClick={handleCloseOntologyDialog}
                className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Schließen
              </button>
              {ttlFile && omnFile && (
                <button
                  className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
                  onClick={handlePushToGithub}
                >
                  Zu GitHub Pushen
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      <VersionBumpDialog
        isOpen={versionBumpDialogOpen}
        onClose={handleCloseVersionBumpDialog}
        onSubmit={handleVersionBumpSubmit}
        currentVersion={latestOntologyVersion}
      />

      {/* Ontology Full View Dialog */}
      {ontologyFullViewOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="w-full max-w-6xl max-h-[90vh] flex flex-col rounded-lg bg-white shadow-lg">
            {/* Dialog Header */}
            <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
              <h2 className="text-lg font-semibold text-gray-800">
                Ontologien Versionen
              </h2>
              <button
                onClick={handleCloseOntologyFullView}
                className="rounded-md p-2 text-gray-400 hover:text-gray-500"
              >
                <XMarkIcon className="h-6 w-6" />
              </button>
            </div>

            {/* Dialog Content */}
            <div className="flex-1 overflow-y-auto px-6 py-4">
              <div className="mb-4">
                <label
                  htmlFor="ontology-version-select"
                  className="block text-sm/6 font-medium text-gray-900"
                >
                  Version auswählen
                </label>
                <div className="relative mt-2">
                  <select
                    id="ontology-version-select"
                    className="peer block w-full cursor-pointer rounded-md bg-white py-1.5 pl-3 pr-10 text-left text-gray-900
                              outline outline-1 -outline-offset-1 outline-gray-300 focus:outline-2 focus:outline-indigo-600
                              sm:text-sm/6 appearance-none disabled:opacity-50 disabled:cursor-not-allowed"
                    value={selectedOntologyTag}
                    onChange={(e) => {
                      const newTag = e.target.value;
                      setSelectedOntologyTag(newTag);
                      if (newTag) fetchOntologyFiles(newTag);
                    }}
                    disabled={ontologyVersionsLoading || ontologyVersions.length === 0}
                  >
                    <option value="">Wähle eine Version...</option>
                    {ontologyVersions.map((tag) => (
                      <option key={tag.name} value={tag.name}>
                        {tag.name}
                      </option>
                    ))}
                  </select>
                  <ChevronDownIcon
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-y-0 right-2 my-auto h-5 w-5 text-gray-500 peer-focus:text-indigo-600"
                  />
                </div>

                {ontologyVersionsLoading && (
                  <p className="mt-2 text-sm text-gray-500">Lade Versionen...</p>
                )}

                {ontologyVersionsError && (
                  <p className="mt-2 text-sm text-red-600">
                    Fehler beim Laden: {ontologyVersionsError}
                  </p>
                )}
              </div>

              {/* File Content Display */}
              {ontologyFileContent && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* {ontologyFileContent.ttl_raw && (
                    <div className="text-sm text-gray-700">
                      <div className="font-medium mb-2">TTL Raw</div>
                      <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 h-[300px] overflow-y-auto">
                        {ontologyFileContent.ttl_raw}
                      </div>
                    </div>
                  )}
                  {ontologyFileContent.omn_raw && (
                    <div className="text-sm text-gray-700">
                      <div className="font-medium mb-2">OMN Raw</div>
                      <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 h-[300px] overflow-y-auto">
                        {ontologyFileContent.omn_raw}
                      </div>
                    </div>
                  )} */}
                  {ontologyFileContent.ttl_processed && (
                    <div className="text-sm text-gray-700">
                      <div className="font-medium mb-2">TTL Processed</div>
                      <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 h-[300px] overflow-y-auto">
                        {ontologyFileContent.ttl_processed}
                      </div>
                    </div>
                  )}
                  {ontologyFileContent.omn_processed && (
                    <div className="text-sm text-gray-700">
                      <div className="font-medium mb-2">OMN Processed</div>
                      <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 h-[300px] overflow-y-auto">
                        {ontologyFileContent.omn_processed}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Dialog Footer */}
            <div className="flex justify-end space-x-2 border-t border-gray-200 px-6 py-4">
              <button
                onClick={handleCloseOntologyFullView}
                className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Schließen
              </button>
            </div>
          </div>
        </div>
      )}
      <OntologyGenerationDialog
        isOpen={generationDialogOpen}
        onClose={() => setGenerationDialogOpen(false)}
        regestId={regestId || ""}
        currentAnnotationVersion={annotationVersion}
        onGenerationSuccess={handleGenerationSuccess}
      />

      <OntologyReviewDialog
        isOpen={reviewDialogOpen}
        onClose={() => {
          setReviewDialogOpen(false)
          setGeneratedOntologyData(null);
          setGeneratedVersion("");
        }}
        regestId={regestId || ""}
        version={generatedVersion}
        annotationVersion={annotationVersion || ""}
        generatedData={generatedOntologyData}
        onRetry={handleRetryGeneration}
        onSuccess={async() => {
          if (onDataUpdate) {
            await onDataUpdate();
          }
        }}
      />
    </div>
  );
};

export default OntologyField;