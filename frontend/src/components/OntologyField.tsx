import React, {useState, useEffect, useCallback} from "react";
import { IOntology } from "../types/regestTypes";
import { WorkflowDialogState } from "../types/workflowTypes";
import { ChevronDownIcon, TrashIcon } from "@heroicons/react/24/outline";
import { XMarkIcon } from '@heroicons/react/24/outline';
import { calculateNextVersion, formatVersionWithoutPrefix } from "../utils/versionUtils";
import VersionBumpDialog from "./VersionBump";
import { useAuth } from "../auth/AuthContext";
import OntologyGenerationDialog from "./OntologyGenerationDialog";
import OntologyReviewDialog from "./OntologyReviewDialog";
import { OntologyGeneratedData } from "../types/ontologyContracts";
import CollapsibleMarkdown from "./CollapsibleMarkdown";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname) ? "http://localhost:8000" : "";

interface OntologyFieldProps {
  ontology?: IOntology;
  regestId?: string;
  annotationVersion?: string;
  onDataUpdate?: () => Promise<void>;
  dialogState?: WorkflowDialogState;
  ontologyReviewVersionFromUrl?: string;
  onDialogStateChange?: (
    nextState: WorkflowDialogState,
    payload?: { nerVersion?: string; ontologyVersion?: string }
  ) => void;
}

interface GitHubTag{
  name: string;
  commit: string;
}

const OntologyField: React.FC<OntologyFieldProps> = ({ 
  ontology, 
  regestId, 
  annotationVersion,
  onDataUpdate,
  dialogState = "none",
  ontologyReviewVersionFromUrl = "",
  onDialogStateChange,
 }) => {
  const { t, i18n } = useTranslation();
  
  const { fetchJSON } = useAuth();

  const [expandedSection, setExpandedSection] = useState(false);
  const toggleBoxes = () => setExpandedSection(!expandedSection);

  const [showExplanation, setShowExplanation] = useState(false);
  const toggleExplanation = () => {
    setShowExplanation((prev) => {
      if (prev) {
        setExpandedExplanation(false);
      }
      return !prev;
    });
  };
  const [expandedExplanation, setExpandedExplanation] = useState(false);
  const toggleExplanationExpanded = () => setExpandedExplanation(!expandedExplanation);

  const ontologyDropdownRef = React.useRef<HTMLDivElement>(null);
  const [ontologyDropdownOpen, setOntologyDropdownOpen] = useState(false);
  const [ontologyDialogOpen, setOntologyDialogOpen] = useState(false);
  const [versionBumpDialogOpen, setVersionBumpDialogOpen] = useState(false);

  // State for file contents
  const [ttlContent, setTtlContent] = useState('');
  const [ttlFile, setTtlFile] = useState<File | null>(null);

  // Version tracking
  const [latestOntologyVersion, setLatestOntologyVersion] = useState('');

  // Ontologyversions
  const [ontologyVersions, setOntologyVersions] = useState<GitHubTag[]>([]);
  const [selectedOntologyTag, setSelectedOntologyTag] = useState<string>("");
  const [ontologyVersionsLoading, setOntologyVersionsLoading] = useState(false);
  const [ontologyVersionsError, setOntologyVersionsError] = useState<string | null>(null);
  
  const [ontologyFullViewOpen, setOntologyFullViewOpen] = useState(false);
  const [ontologyFileContent, setOntologyFileContent] = useState<{
    ttl_raw?: string;
    ttl_processed?: string;
  } | null>(null);

  const [generationDialogOpen, setGenerationDialogOpen] = useState(false);
  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [generatedOntologyData, setGeneratedOntologyData] = useState<OntologyGeneratedData | null>(null);
  const [generatedVersion, setGeneratedVersion] = useState<string>("");

  useEffect(() => {
    if (dialogState === "ontology-generate") {
      setGenerationDialogOpen(true);
      if (!generatedVersion) {
        setReviewDialogOpen(false);
      }
      return;
    }

    if (dialogState === "ontology-review") {
      const versionForReview = ontologyReviewVersionFromUrl || generatedVersion;
      if (versionForReview) {
        setGeneratedVersion(versionForReview);
        setReviewDialogOpen(true);
      } else {
        setReviewDialogOpen(false);
      }
      setGenerationDialogOpen(false);
      return;
    }

    setGenerationDialogOpen(false);
    setReviewDialogOpen(false);
  }, [dialogState, ontologyReviewVersionFromUrl, generatedVersion]);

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
        throw new Error(data.error || t("ontologyField.errors.fetchVersions"));
      }
    } catch (err) {
      setOntologyVersionsError(err instanceof Error ? err.message : t("ontologyField.errors.unknown"));
    } finally {
      setOntologyVersionsLoading(false);
    }
  };

  fetchOntologyVersions();
  } , [ontology?.version, fetchJSON, t]);

  // fetch ontology files
  const fetchOntologyFiles = useCallback(async (tag: string) => {
  try {
    const data = await fetchJSON(`${API_BASE}/api/github_ontology/files/${tag}`);
    if (data.success) {
      const files: { ttl_raw?: string; ttl_processed?: string; } = {};
      
      if (data.files.ttl_raw?.content) files.ttl_raw = data.files.ttl_raw.content;
      if (data.files.ttl_processed?.content) files.ttl_processed = data.files.ttl_processed.content;
      
      setOntologyFileContent(files);
    } else {
      throw new Error(data.error || t("ontologyField.errors.fetchFiles"));
    }
    } catch (err) {
    console.error("Error fetching ontology files:", err);
    setOntologyFileContent(null);
    }
  }, [fetchJSON, t]);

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
    setTtlFile(null);
  };

  const fetchLatestOntologyVersion = async () => {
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
      }
  }

  const handlePushToGithub = async () => {
    await fetchLatestOntologyVersion();
    setVersionBumpDialogOpen(true);
  }

  const handleVersionBumpSubmit = async (versionType: 'major' | 'minor' | 'patch', commitMessage: string) => {
    if (!ttlFile) {
      console.error('TTL file is required');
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
        setTtlContent('');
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

  const removeFile = () => {
      setTtlFile(null);
      setTtlContent('');
  };

  const handleGenerationSuccess = (data: OntologyGeneratedData, version: string) => {
    setGeneratedOntologyData(data); 
    setGeneratedVersion(version);
    setGenerationDialogOpen(false);
    setReviewDialogOpen(true);
    onDialogStateChange?.("ontology-review", { ontologyVersion: version });
  }

  const handleRetryGeneration = () => {
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setGenerationDialogOpen(true);
    onDialogStateChange?.("ontology-generate");
  }

  const [tboxWidth, setTboxWidth] = useState(50);
  const containerRef = React.useRef<HTMLDivElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleMouseDown = (e: React.MouseEvent) => {
    e.preventDefault();          // avoids text selection
    setIsDragging(true);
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
            {t("ontologyField.createdAt", {
              date: new Date(ontology.date).toLocaleDateString(i18n.language === "en" ? "en-US" : "de-DE"),
            })}
          </span>
        )}
        
        {/* Action Bar */}
        <div className="flex space-x-2">
          {regestId && (
            <button
              type="button"
              onClick={() => {
                setGeneratedOntologyData(null);
                setGeneratedVersion("");
                setReviewDialogOpen(false);
                setGenerationDialogOpen(true);
                onDialogStateChange?.("ontology-generate");
              }}
              className="inline-flex items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              {t("ontologyField.generate")}
            </button>
          )}
          {/* Ontology Button/Dropdown */}
          <div className="relative" ref={ontologyDropdownRef}>
            <button
              type="button"
              onClick={() => setOntologyDropdownOpen(!ontologyDropdownOpen)}
              className="inline-flex items-center px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
            >
              {t("ontologyField.versioning")}
              <ChevronDownIcon className={`ml-2 h-4 w-4 transition-transform ${ontologyDropdownOpen ? 'rotate-180' : ''}`} />
            </button>
            
            {ontologyDropdownOpen && (
              <div className="absolute right-0 mt-2 w-80 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 z-10 border border-gray-200">
                <div className="py-3 px-4 bg-gradient-to-b from-gray-50 to-white">
                  {ontology?.version ? (
                    <p className="text-sm text-gray-700 mb-2">
                      {t("ontologyField.version", { version: ontology.version })}
                    </p>
                  ) : (
                    <p className="text-sm text-gray-400 mb-2">
                      {t("ontologyField.noVersionHint")}
                    </p>
                  )}
                  <div className="mt-2 space-y-2">
                    <button
                      type="button"
                      onClick={handleOpenOntologyDialog}
                      className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                    >
                      {t("ontologyField.import")}
                    </button>
                    <button
                      type="button"
                      onClick={handleOpenOntologyFullView}
                      className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                    >
                      {t("ontologyField.fullView")}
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
          <div className="px-4 pt-4">
            <button
              onClick={toggleExplanation}
              className="text-sm font-medium text-blue-600 hover:text-blue-800 transition-colors"
            >
              {showExplanation ? t("ontologyField.hideReasoning") : t("ontologyField.showReasoning")}
            </button>
          </div>

          {showExplanation && (
            <div className="px-4 py-3">
              <div className="rounded-md border border-gray-200 bg-gray-50 p-3">
                <div className="mb-2 text-sm font-medium text-gray-700">
                  {t("ontologyField.modelingDecisions")}
                </div>
                <div
                  className={
                    expandedExplanation
                      ? ""
                      : "max-h-[340px] overflow-y-auto pr-1"
                  }
                >
                  <CollapsibleMarkdown markdown={ontology.explanation || ""} />
                </div>
                <div className="mt-2">
                  <button
                    onClick={toggleExplanationExpanded}
                    className="text-sm text-blue-600 hover:text-blue-800 transition-colors"
                  >
                    {expandedExplanation ? t("ontologyField.showLess") : t("ontologyField.showMore")}
                  </button>
                </div>
              </div>
            </div>
          )}

          <div className="flex h-full gap-2 p-4" ref={containerRef}>
            {/* TBOX Column */}
            <div className="text-sm text-gray-700 flex flex-col" style={{ width: `${tboxWidth}%` }}>
              <div className="font-medium mb-2">{t("ontologyField.tboxSchema")}</div>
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
                  {expandedSection ? t("ontologyField.showLess") : t("ontologyField.showMore")}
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
              <div className="font-medium mb-2">{t("ontologyField.aboxInstances")}</div>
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
        </div>
      )}

      {/* Ontology Import Dialog */}
      {ontologyDialogOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="w-full max-w-2xl flex flex-col rounded-lg bg-white shadow-lg">
            {/* Dialog Header */}
            <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
                <h2 className="text-lg font-semibold text-gray-800">{t("ontologyField.importTitle")}</h2>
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
                  {t("ontologyField.ttlFile")}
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
                      {t("ontologyField.ttlDropzone")}
                    </p>
                    <p className="text-xs text-gray-500 mt-1">
                      {t("ontologyField.ttlFormat")}
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between bg-green-50 p-3 rounded border border-green-200">
                      <span className="text-sm text-green-700 font-medium">✓ {ttlFile.name}</span>
                      <button
                        onClick={removeFile}
                        className="text-gray-400 hover:text-red-600 transition-colors"
                        title={t("ontologyField.removeFile")}
                      >
                        <TrashIcon className="h-4 w-4" />
                      </button>
                    </div>
                    <div>
                      <p className="text-xs font-medium text-gray-700 mb-1">{t("ontologyField.preview")}:</p>
                      <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 max-h-40 overflow-y-auto">
                        {ttlContent}
                      </div>
                    </div>
                  </div>
                )}
              </div>
              
              <div className="pt-2">
                <p className="text-xs text-gray-500">
                   {t("ontologyField.importHint")}
                </p>
              </div>
            </div>

            {/* Dialog Footer */}
            <div className="flex justify-end space-x-2 border-t border-gray-200 px-6 py-4">
              <button
                onClick={handleCloseOntologyDialog}
                className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                {t("common.close")}
              </button>
              {ttlFile && (
                <button
                  className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
                  onClick={handlePushToGithub}
                >
                  {t("ontologyField.pushGithub")}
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
                <h2 className="text-lg font-semibold text-gray-800">{t("ontologyField.ontologyVersions")}</h2>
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
                  {t("ontologyField.selectVersion")}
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
                    <option value="">{t("ontologyField.chooseVersion")}</option>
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
                  <p className="mt-2 text-sm text-gray-500">{t("ontologyField.loadingVersions")}</p>
                )}

                {ontologyVersionsError && (
                  <p className="mt-2 text-sm text-red-600">
                    {t("ontologyField.errorLoading", { error: ontologyVersionsError })}
                  </p>
                )}
              </div>

              {/* File Content Display */}
              {ontologyFileContent && (
                <div className="flex justify-end space-x-2 border-t border-gray-200 px-6 py-4">
                  {ontologyFileContent.ttl_processed && (
                    <div className="text-sm text-gray-700">
                      <div className="font-medium mb-2">{t("ontologyField.ttlProcessed")}</div>
                      <div className="font-mono text-xs whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 h-[300px] overflow-y-auto">
                        {ontologyFileContent.ttl_processed}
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
                {t("common.close")}
              </button>
            </div>
          </div>
        </div>
      )}
      <OntologyGenerationDialog
        isOpen={generationDialogOpen}
        onClose={() => {
          setGenerationDialogOpen(false);
          onDialogStateChange?.("none");
        }}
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
          onDialogStateChange?.("none");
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
          onDialogStateChange?.("none");
        }}
      />
    </div>
  );
};

export default OntologyField;
