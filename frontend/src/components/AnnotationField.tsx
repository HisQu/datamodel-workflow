import React, { useState, useEffect } from "react";
import { IHeader, ISubentry, IAnnotationGuidelineDelta } from "../types/regestTypes";
import { ChevronDownIcon, ChevronUpIcon } from "@heroicons/react/20/solid";
import { XMarkIcon, PencilIcon } from '@heroicons/react/24/outline';
import ReactMarkdown from "react-markdown";
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw'; // TODO: check if we really need this
import rehypeSlug from 'rehype-slug';
import rehypeAutolinkHeadings from 'rehype-autolink-headings';
import VersionBumpDialog from "./VersionBump";
import { calculateNextVersion, formatVersionWithoutPrefix } from "../utils/versionUtils";

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

//TODO: add response when update succeeds or fails

interface AnnotationFieldProps {
  header: IHeader;
  subentries: Record<string, ISubentry>;
  annotation_guideline_delta?: IAnnotationGuidelineDelta;
}

interface GitHubTag{
  name: string;
  commit: string;
}

const AnnotationField: React.FC<AnnotationFieldProps> = ({
  header,
  subentries,
  annotation_guideline_delta,
}) => {
  const [headerExpanded, setHeaderExpanded] = useState(false);
  const toggleHeader = () => setHeaderExpanded(!headerExpanded);

  const [expandedSubentryKeys, setExpandedSubentryKeys] = useState<Set<string>>(new Set());
  const toggleSubentry = (key: string) => {
    setExpandedSubentryKeys(prevState => {
      const newState = new Set(prevState);
      if (newState.has(key)) {
        newState.delete(key);
      } else {
        newState.add(key);
      }
      return newState;
    });
  };

  const [tags, setTags] = useState<GitHubTag[]>([]);
  const [selectedTag, setSelectedTag] = useState<string>("");
  const [tagsLoading, setTagsLoading] = useState(true);
  const [tagsError, setTagsError] = useState<string | null>(null);

  // on mount/versionchange fetch all tags, if possible select the provided one, if not default to the latest one
  useEffect(() => {
    const fetchTags = async () => {
      try {
        const response = await fetch(`${API_BASE}/api/github/tags`);
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }
        const data = await response.json();
        if (data.success) {
          setTags(data.tags);
          
          // Try setting the selected tag to provided one / latest one
          if (data.tags.length > 0) {
            const currentVersion = "v" + annotation_guideline_delta?.version?.toString();
            const matchingTag = data.tags.find((tag: { name: string | undefined; }) => tag.name === currentVersion);
            
            if (matchingTag) {
              setSelectedTag(matchingTag.name);
            } else {
              setSelectedTag(data.tags[0].name);
              console.log(data.tags[0].name)
            }
          }
        } else {
          throw new Error(data.error || 'Failed to fetch tags');
        }
      } catch (err) {
        setTagsError(err instanceof Error ? err.message : 'An error occurred');
      } finally {
        setTagsLoading(false);
      }
    };

    fetchTags();
  }, [annotation_guideline_delta?.version]);


  const fetchGuidelineContent = async (tag: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/github/file/${tag}`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data = await response.json();
      if (data.success) {
        setGuidelineContent(data.content);
        setEditedContent(data.content);
      } else {
        throw new Error(data.error || 'Failed to fetch guideline content');
      }
    } catch (err) {
      console.error("Error fetching guideline content:", err);
      setGuidelineContent(`# Error loading guideline file: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const [guidelineDialogOpen, setGuidelineDialogOpen] = useState(false);
  const [guidelineContent, setGuidelineContent] = useState<string | null>(null);
  const [selectedFileName, setSelectedFileName] = useState<string>("");

  const[isEditMode, setIsEditMode] = useState(false);
  const[editedContent, setEditedContent] = useState<string>("");
  const[versionBumpDialogOpen, setVersionBumpDialogOpen] = useState(false);
  const[isLatestVersion, setIsLatestVersion] = useState(false);

  
  useEffect(() => {
    if (guidelineDialogOpen && selectedTag) {
      fetchGuidelineContent(selectedTag);
    }
  }, [guidelineDialogOpen, selectedTag]);

  const handleOpenGuidelineDialog = () => {
    setGuidelineDialogOpen(true);
    setIsEditMode(false);
  };

  const handleCloseGuidelineDialog = () => {
    setGuidelineDialogOpen(false);
    setIsEditMode(false);
  };

  const handleEnterEditMode = () => {
    setIsEditMode(true);
  }

  // later this should reload the fetched updated guidelines or temporary show mocked edits
  const handleExitEditMode = () => {
    setIsEditMode(false);
    setEditedContent(guidelineContent || "");
  }

  const handleSaveChanges = () => {
    setVersionBumpDialogOpen(true);
  }

  const handleVersionBumpSubmit = async (versionType: 'major' | 'minor' | 'patch', commitMessage: string) => {
    try {
      const nextVersion = formatVersionWithoutPrefix(calculateNextVersion(selectedTag, versionType));

      const response = await fetch(`${API_BASE}/api/github/release`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          version: nextVersion,
          guide_content: editedContent,
          changelog_entry: commitMessage,
          commit_prefix: `[${versionType.toUpperCase()}] `
        }),
      });

      const result = await response.json();

      if (response.ok && result.success) {
        // Update local content with the saved version
        setGuidelineContent(editedContent);
        setIsEditMode(false);
        setVersionBumpDialogOpen(false);

        // Refresh tags to include the new version
        const tagsResponse = await fetch(`${API_BASE}/api/github/tags`);
        if (tagsResponse.ok) {
          const tagsData = await tagsResponse.json();
          if (tagsData.success) {
            setTags(tagsData.tags);
            setSelectedTag(result.tag); // Use the returned tag name
          }
        }
      } else {
        throw new Error(result.error || 'Failed to create new version');
      }
    } catch (err) {
      console.error('Error creating new version:', err);
    }
  };

  const handleCloseVersionBumpDialog = () => {
    setVersionBumpDialogOpen(false);
  };

  useEffect(() => {
    if (tags.length > 0 && selectedTag) {
      const latestTag = tags[0].name; // descending order
      setIsLatestVersion(selectedTag === latestTag);
    }
  }, [tags, selectedTag]);

  const importDropdownRef = React.useRef<HTMLDivElement>(null);
  const guidelineDropdownRef = React.useRef<HTMLDivElement>(null);
  
  const [importDropdownOpen, setImportDropdownOpen] = useState(false);
  const [guidelineDropdownOpen, setGuidelineDropdownOpen] = useState(false);

  // Close dropdowns when clicking outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (importDropdownRef.current && !importDropdownRef.current.contains(event.target as Node)) {
        setImportDropdownOpen(false);
      }
      if (guidelineDropdownRef.current && !guidelineDropdownRef.current.contains(event.target as Node)) {
        setGuidelineDropdownOpen(false);
      }
    }
    
    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  return (
    <div>
      <div className="px-4 sm:px-0 flex justify-between items-center">
        <h3 className="text-base font-semibold text-gray-900">
          Annotationen
          {annotation_guideline_delta?.version && (
            <span className="ml-2 text-sm text-gray-500 font-normal">
              v{annotation_guideline_delta.version}
            </span>
          )}
        </h3>
        
        {/* Action Bar */}
        <div className="flex space-x-2">
          {/* Import Dropdown */}
          <div className="relative" ref={importDropdownRef}>
            <button
              type="button"
              onClick={() => setImportDropdownOpen(!importDropdownOpen)}
              className="inline-flex items-center px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
            >
              Import
              <ChevronDownIcon className={`ml-2 h-4 w-4 transition-transform ${importDropdownOpen ? 'rotate-180' : ''}`} />
            </button>

            {importDropdownOpen && (
              <div className="absolute right-0 mt-2 w-80 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 z-10 border border-gray-200">
                <div className="py-3 px-4 bg-gradient-to-b from-gray-50 to-white">
                  <p className="text-sm font-medium text-gray-900 border-b border-gray-100 pb-2">Annotation Import</p>
                  <div className="mt-3">
                    <input
                      type="file"
                      id="select_annotation"
                      className="hidden"
                      onChange={(e) => {
                        const fileName = e.target.files?.[0]?.name || "";
                        setSelectedFileName(fileName);
                        console.log("Chosen file: ", e.target.files?.[0]);
                      }}
                    />
                    <div className="flex flex-col space-y-3">
                      <label
                        htmlFor="select_annotation"
                        className="inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                      >
                        Wähle Datei
                      </label>
                      
                      <span className="text-sm text-gray-600">
                        {selectedFileName || "Keine Datei ausgewählt"}
                      </span>
                      
                      <button
                        type="button"
                        className={`inline-flex justify-center items-center px-4 py-2 rounded-md text-sm font-medium shadow-sm
                          ${selectedFileName 
                            ? 'bg-green-600 text-white hover:bg-green-500' 
                            : 'bg-gray-100 text-gray-400 cursor-not-allowed'}`}
                        disabled={!selectedFileName}
                        onClick={() => {
                          console.log("Importing annotation from:", selectedFileName);
                          setSelectedFileName("");
                          setImportDropdownOpen(false);
                        }}
                      >
                        Import Annotation
                      </button>
                    </div>
                    <p className="mt-2 text-xs text-gray-500">
                      Lädt Annotationen aus einer JSON-Datei (Format wie vom NER-Assi erzeugt) und überschreibt die aktuellen Annotationen.
                    </p>
                  </div>
                </div>
              </div>
            )}
          </div>
          
          {/* Guidelines Button/Dropdown */}
          {annotation_guideline_delta && (
            <div className="relative" ref={guidelineDropdownRef}>
              <button
                type="button"
                onClick={() => setGuidelineDropdownOpen(!guidelineDropdownOpen)}
                className="inline-flex items-center px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
              >
                Richtlinien
                <ChevronDownIcon className={`ml-2 h-4 w-4 transition-transform ${guidelineDropdownOpen ? 'rotate-180' : ''}`} />
              </button>
              
              {guidelineDropdownOpen && (
              <div className="absolute right-0 mt-2 w-80 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 z-10 border border-gray-200">
                <div className="py-3 px-4 bg-gradient-to-b from-gray-50 to-white">
                  <p className="text-sm font-medium text-gray-900 border-b border-gray-100 pb-2">Annotationsrichtlinien v{annotation_guideline_delta.version}</p>
                  <div className="mt-2 text-sm text-gray-500">
                    {annotation_guideline_delta.changes_summary && (
                      <p className="mb-3">
                        <span className="font-medium">Letzte Änderungen: </span>
                        <span>{annotation_guideline_delta.changes_summary}</span>
                      </p>
                    )}
                    {annotation_guideline_delta && (
                      <button
                        type="button"
                        onClick={() => {
                          handleOpenGuidelineDialog();
                          setGuidelineDropdownOpen(false);
                        }}
                        className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                      >
                        Vollansicht
                      </button>
                    )}
                  </div>
                </div>
              </div>
              )}
            </div>
          )}
        </div>
      </div>
      
      <div className="mt-6 border-t border-gray-100">
        <dl className="divide-y divide-gray-100">
          {/* Header */}
          <div className="px-4 py-6 sm:px-0">
            <dt className="text-sm font-medium text-gray-900 flex items-center gap-1 flex-wrap">Header</dt>
            <dd className="mt-1 text-sm text-gray-500">
              <div className="flex items-center justify-between gap-1 flex-wrap">
                <span>{header.text}</span>
                {header.entities && header.entities.length > 0 && (
                  <button
                    type="button"
                    onClick={toggleHeader}
                    className="inline-flex items-center ml-1 gap-1 px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                    >
                    {headerExpanded ? (
                      <>
                      Weniger
                      <ChevronUpIcon className="h-4 w-4 text-gray-500" />
                      </> 
                    ) : (
                      <>
                      Mehr
                      <ChevronDownIcon className="ml-2 h-4 w-4 text-gray-500" />
                      </>
                    )}
                    </button>
                )}
              </div>
            </dd>
            {/* Entities in Header, visible only when expanded */}
            {header.entities && header.entities.length > 0 && headerExpanded && (
              <div className="mt-4">
                <table className="min-w-full divide-y divide-gray-300">
                  <thead>
                    <tr>
                      <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">Entität</th>
                      <th className="px-3 py-3.5 text-left text-sm font-semibold text-gray-900">Instanz</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {header.entities.map((entity, i) => (
                      <tr key={i}>
                        <td className="whitespace-nowrap py-4 pl-4 pr-3 text-sm font-medium text-gray-900">
                          {entity.type}
                        </td>
                        <td className="whitespace-nowrap px-3 py-4 text-sm text-gray-500">
                          {entity.value}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Subentries */}
          {Object.entries(subentries).map(([key, sub]) => (
            <div key={key} className="px-4 py-6 sm:px-0">
              <dt className="text-sm font-medium text-gray-900">
                Untereintrag {key}
              </dt>
              <dd className="mt-1 text-sm text-gray-500">
                <div className="flex items-center justify-between gap-1 flex-wrap">
                  <span>{sub.text}</span>
                    {sub.entities && sub.entities.length > 0 && (
                      <button
                        type="button"
                        onClick={() => toggleSubentry(key)}
                        className="inline-flex items-center ml-1 gap-1 px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                        >
                        {expandedSubentryKeys.has(key) ? (
                          <>
                          Weniger
                          <ChevronUpIcon className="ml-2 h-4 w-4 text-gray-500 " />
                          </> 
                        ) : (
                          <>
                          Mehr
                          <ChevronDownIcon className="ml-2 h-4 w-4 text-gray-500" />
                          </>
                        )}
                      </button>
                    )}
                </div>
              </dd>
              {sub.entities && sub.entities.length > 0 && expandedSubentryKeys.has(key) && (
                <div className="mt-4">
                  <table className="min-w-full divide-y divide-gray-300">
                    <thead>
                      <tr>
                        <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">Entität</th>
                        <th className="px-3 py-3.5 text-left text-sm font-semibold text-gray-900">Instanz</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-200">
                      {sub.entities.map((entity, i) => (
                        <tr key={i}>
                          <td className="whitespace-nowrap py-4 pl-4 pr-3 text-sm font-medium text-gray-900">
                            {entity.type}
                          </td>
                          <td className="whitespace-nowrap px-3 py-4 text-sm text-gray-500">
                            {entity.value}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ))}
        </dl>
      </div>

      {/* Guidelines Full View Dialog */}
      {guidelineDialogOpen && (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
        <div className="w-full max-w-4xl max-h-[90vh] flex flex-col rounded-lg bg-white shadow-lg">
          {/* Dialog Header */}
          <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
            <h2 className="text-lg font-semibold text-gray-800">
              Annotationsrichtlinien v{annotation_guideline_delta?.version}
            </h2>
            <div className="flex items-center space-x-2">
              {!isEditMode && isLatestVersion ? (
                <button
                  onClick={handleEnterEditMode}
                  className="inline-flex items-center rounded-md p-2 text-gray-400 hover:text-gray-500 hover:bg-gray-100"
                  title="Bearbeiten"
                >
                  <PencilIcon className="h-5 w-5"></PencilIcon>
                </button>
              ): null}
              <button
                onClick={handleCloseGuidelineDialog}
                className="rounded-md p-2 text-gray-400 hover:text-gray-500"
              >
              {/* X‑Icon */}
              <XMarkIcon className="h-6 w-6" />
              </button>
            </div>
          </div>

          {/* Dialog Content */}
          <div className="flex-1 overflow-y-auto px-6 py-4">
            <div className="mb-4">
              <label
                htmlFor="version-select"
                className="block text-sm/6 font-medium text-gray-900"
              >
                Version auswählen
              </label>
              <div className="relative mt-2">
                <select
                  id="version-select"
                  className="peer block w-full cursor-pointer rounded-md bg-white py-1.5 pl-3 pr-10 text-left text-gray-900
                            outline outline-1 -outline-offset-1 outline-gray-300 focus:outline-2 focus:outline-indigo-600
                            sm:text-sm/6 appearance-none disabled:opacity-50 disabled:cursor-not-allowed"
                  value={selectedTag}
                  onChange={(e) => {
                    const newTag = e.target.value;
                    setSelectedTag(newTag);
                    if (newTag) fetchGuidelineContent(newTag);
                  }}
                  disabled={tagsLoading || tags.length === 0 || isEditMode}
                >
                  <option value="">Wähle eine Version...</option>
                  {tags.map((tag) => (
                    <option key={tag.name} value={tag.name}>
                      Version {tag.name}
                    </option>
                  ))}
                </select>
                <ChevronDownIcon
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-y-0 right-2 my-auto h-5 w-5 text-gray-500
                            peer-focus:text-indigo-600"
                />
              </div>

              {tagsLoading && (
                <p className="mt-2 text-sm text-gray-500">Lade Versionen...</p>
              )}

              {tagsError && (
                <p className="mt-2 text-sm text-red-600">
                  Error loading versions: {tagsError}
                </p>
              )}
            </div>
            {/** Edit Mode */}
            { isEditMode ? (
              <div className="space-y-4">
                <label htmlFor="edit-content" className="block text-sm font-medium text-gray-900">
                  Inhalt bearbeiten
                </label>
                <textarea
                  id="edit-content"
                  value={editedContent}
                  onChange={(e) => setEditedContent(e.target.value)}
                  className="w-full h-96 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:out"
                  placeholder="Inhalt hier eingeben">
                </textarea>
                <div className="flex justify-between">
                  <p className="text-sm text-gray-500">
                    Verwenden Sie Markdown-Syntax für die Formatierung
                  </p>
                  <p className="text-sm text-gray-500">
                    {editedContent.length} Zeichen
                  </p>
                </div>
              </div>
            ): (
              /* View Mode */
              <article className="prose light:prose-light dark:prose-dark w-full max-w-none break-word">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                rehypePlugins={[
                  rehypeRaw,
                  rehypeSlug,
                  [rehypeAutolinkHeadings, { behavior: 'wrap' }],
                ]}
              >
                {guidelineContent || ""}
              </ReactMarkdown>
            </article>
            )}
          </div>

          {/* Dialog Footer */}
          <div className="flex justify-end space-x-2 border-t border-gray-200 px-6 py-4">
            <div className="flex space-x-2">
              {isEditMode ? (
                <>
                  <button
                    onClick={handleExitEditMode}
                    className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
                  >
                    Abbrechen
                  </button>
                  <button
                    onClick={handleSaveChanges}
                    className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
                  >
                    Änderungen speichern
                  </button>
                </>
              ) : (
                <button
                  onClick={handleCloseGuidelineDialog}
                  className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Schließen
                </button>
              )}
            </div>
            {/* Version Bump Dialog */}
            <VersionBumpDialog
              isOpen={versionBumpDialogOpen}
              onClose={handleCloseVersionBumpDialog}
              onSubmit={handleVersionBumpSubmit}
              currentVersion={selectedTag}
            />
          </div>
        </div>
      </div>
    )}

    </div>
    
  );
};

export default AnnotationField;