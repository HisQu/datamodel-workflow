import React, { useState, useEffect, useCallback } from "react";
import { IHeader, ISubentry, IAnnotationGuidelineDelta } from "../types/regestTypes";
import { WorkflowDialogState } from "../types/workflowTypes";
import { ChevronDownIcon, ChevronUpIcon } from "@heroicons/react/20/solid";
import { XMarkIcon } from '@heroicons/react/24/outline';
import ReactMarkdown from "react-markdown";
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw';
import rehypeSlug from 'rehype-slug';
import rehypeAutolinkHeadings from 'rehype-autolink-headings';
import { useAuth } from '../auth/AuthContext';
import { useTranslation } from "react-i18next";
import NERGenerationDialog from "./NerDialog";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname) ? "http://localhost:8000" : "";

//TODO: add response when update succeeds or fails

interface AnnotationFieldProps {
  header: IHeader;
  subentries: Record<string, ISubentry>;
  annotation_guideline_delta?: IAnnotationGuidelineDelta;
  regestId?: string;
  onDataUpdate?: () => Promise<void>;
  dialogState?: WorkflowDialogState;
  nerReviewVersionFromUrl?: string;
  onDialogStateChange?: (
    nextState: WorkflowDialogState,
    payload?: { nerVersion?: string; ontologyVersion?: string }
  ) => void;
}

interface GitHubTag{
  name: string;
  commit: string;
}

const AnnotationField: React.FC<AnnotationFieldProps> = ({
  header,
  subentries,
  annotation_guideline_delta,
  regestId,
  onDataUpdate,
  dialogState = "none",
  nerReviewVersionFromUrl = "",
  onDialogStateChange,
}) => {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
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

  const [nerDialogOpenFallback, setNerDialogOpenFallback] = useState(false);
  const isDialogStateControlled = typeof onDialogStateChange === "function";
  const nerDialogOpen = isDialogStateControlled
    ? dialogState === "ner-generate" || dialogState === "ner-review"
    : nerDialogOpenFallback;

  // on mount/versionchange fetch all tags, if possible select the provided one, if not default to the latest one
  useEffect(() => {
    const fetchTags = async () => {
      try {
        const data = await fetchJSON(`${API_BASE}/api/github_annotation/tags`);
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
          throw new Error(data.error || t("annotationField.errors.fetchTags"));
        }
      } catch (err) {
        setTagsError(err instanceof Error ? err.message : t("annotationField.errors.unknown"));
      } finally {
        setTagsLoading(false);
      }
    };

    fetchTags();
  }, [annotation_guideline_delta?.version, fetchJSON, t]);


  const fetchGuidelineContent = useCallback( async (tag: string) => {
    try {
      const data = await fetchJSON(`${API_BASE}/api/github_annotation/file/${tag}`);
      if (data.success) {
        setGuidelineContent(data.content);
      } else {
        throw new Error(data.error || t("annotationField.errors.fetchGuideline"));
      }
    } catch (err) {
      console.error("Error fetching guideline content:", err);
      setGuidelineContent(`# Error loading guideline file: ${err instanceof Error ? err.message : String(err)}`);
    }
  }, [fetchJSON, t]);

  const [guidelineDialogOpen, setGuidelineDialogOpen] = useState(false);
  const [guidelineContent, setGuidelineContent] = useState<string | null>(null);

  
  useEffect(() => {
    if (guidelineDialogOpen && selectedTag) {
      fetchGuidelineContent(selectedTag);
    }
  }, [guidelineDialogOpen, selectedTag, fetchGuidelineContent]);

  const handleOpenGuidelineDialog = () => {
    setGuidelineDialogOpen(true);
  };

  const handleCloseGuidelineDialog = () => {
    setGuidelineDialogOpen(false);
  };

  const guidelineDropdownRef = React.useRef<HTMLDivElement>(null);
  
  const [guidelineDropdownOpen, setGuidelineDropdownOpen] = useState(false);

  // Close dropdowns when clicking outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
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
          {t("annotationField.title")}
          {annotation_guideline_delta?.version && (
            <span className="ml-2 text-sm text-gray-500 font-normal">
              v{annotation_guideline_delta.version}
            </span>
          )}
        </h3>
        
        {/* Action Bar */}
        <div className="flex space-x-2">
          {/* Generate NER Annotations Button */}
          {regestId && (
            <button
              type="button"
              onClick={() => {
                if (isDialogStateControlled) {
                  onDialogStateChange?.("ner-generate");
                } else {
                  setNerDialogOpenFallback(true);
                }
              }}
              className="inline-flex items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500"
            >
              {t("annotationField.generate")}
            </button>
          )}
          
          {/* Guidelines Button/Dropdown */}
          <div className="relative" ref={guidelineDropdownRef}>
            <button
              type="button"
              onClick={() => setGuidelineDropdownOpen(!guidelineDropdownOpen)}
              className="inline-flex items-center px-3 py-1.5 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
            >
              {t("annotationField.guidelines")}
              <ChevronDownIcon className={`ml-2 h-4 w-4 transition-transform ${guidelineDropdownOpen ? 'rotate-180' : ''}`} />
            </button>
            
            {guidelineDropdownOpen && (
            <div className="absolute right-0 mt-2 w-80 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 z-10 border border-gray-200">
              <div className="py-3 px-4 bg-gradient-to-b from-gray-50 to-white">
                <p className="text-sm font-medium text-gray-900 border-b border-gray-100 pb-2">
                  {t("annotationField.guidelineVersion", {
                    version: annotation_guideline_delta?.version ? `v${annotation_guideline_delta.version}` : "",
                  })}
                </p>
                <div className="mt-2 text-sm text-gray-500">
                  {annotation_guideline_delta?.changes_summary && (
                    <p className="mb-3">
                      <span className="font-medium">{t("annotationField.latestChanges")} </span>
                      <span>{annotation_guideline_delta.changes_summary}</span>
                    </p>
                  )}
                  {!annotation_guideline_delta && (
                    <p className="mb-3 text-xs text-gray-400">
                      {t("annotationField.notAnnotatedHint")}
                    </p>
                  )}
                    <button
                      type="button"
                      onClick={() => {
                        handleOpenGuidelineDialog();
                        setGuidelineDropdownOpen(false);
                      }}
                      className="w-full inline-flex justify-center items-center px-3 py-1.5 border border-blue-300 text-sm font-medium rounded-md shadow-sm text-blue-700 bg-blue-50 hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                    >
                      {t("annotationField.fullView")}
                    </button>
                </div>
              </div>
            </div>
            )}
          </div>
        </div>
      </div>
      
      <div className="mt-6 border-t border-gray-100">
        <dl className="divide-y divide-gray-100">
          {/* Header */}
          <div className="px-4 py-6 sm:px-0">
            <dt className="text-sm font-medium text-gray-900 flex items-center gap-1 flex-wrap">{t("annotationField.header")}</dt>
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
                      {t("annotationField.less")}
                      <ChevronUpIcon className="h-4 w-4 text-gray-500" />
                      </> 
                    ) : (
                      <>
                      {t("annotationField.more")}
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
                      <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">{t("annotationField.entity")}</th>
                      <th className="px-3 py-3.5 text-left text-sm font-semibold text-gray-900">{t("annotationField.instance")}</th>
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
                {t("annotationField.subentry", { key })}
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
                          {t("annotationField.less")}
                          <ChevronUpIcon className="ml-2 h-4 w-4 text-gray-500 " />
                          </> 
                        ) : (
                          <>
                          {t("annotationField.more")}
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
                        <th className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-gray-900">{t("annotationField.entity")}</th>
                        <th className="px-3 py-3.5 text-left text-sm font-semibold text-gray-900">{t("annotationField.instance")}</th>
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
              {t("annotationField.guidelineDialogTitle", {
                version: annotation_guideline_delta?.version || "",
              })}
            </h2>
            <button
              onClick={handleCloseGuidelineDialog}
              className="rounded-md p-2 text-gray-400 hover:text-gray-500"
            >
              <XMarkIcon className="h-6 w-6" />
            </button>
          </div>

          {/* Dialog Content */}
          <div className="flex-1 overflow-y-auto px-6 py-4">
            <div className="mb-4">
              <label
                htmlFor="version-select"
                className="block text-sm/6 font-medium text-gray-900"
              >
                {t("annotationField.selectVersion")}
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
                  disabled={tagsLoading || tags.length === 0}
                >
                  <option value="">{t("annotationField.chooseVersion")}</option>
                  {tags.map((tag) => (
                    <option key={tag.name.substring(1)} value={tag.name}>
                      {t("annotationField.versionLabel", { version: tag.name.substring(1) })}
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
                <p className="mt-2 text-sm text-gray-500">{t("annotationField.loadingVersions")}</p>
              )}

              {tagsError && (
                <p className="mt-2 text-sm text-red-600">
                  {t("annotationField.errorLoadingVersions", { error: tagsError })}
                </p>
              )}
              
              <p className="mt-2 text-xs text-gray-500">
                {t("annotationField.guidelineReadOnlyHint")}
              </p>
            </div>

          {/* View Mode Only */}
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
          </div>

          {/* Dialog Footer */}
          <div className="flex justify-end space-x-2 border-t border-gray-200 px-6 py-4">
            <button
              onClick={handleCloseGuidelineDialog}
              className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              {t("common.close")}
            </button>
          </div>
        </div>
      </div>
    )}

    {/* NER Generation Dialog */}
    <NERGenerationDialog
      isOpen={nerDialogOpen}
      onClose={() => {
        if (isDialogStateControlled) {
          onDialogStateChange?.("none");
        } else {
          setNerDialogOpenFallback(false);
        }
      }}
      regestId={regestId || ""}
      currentGuidelineVersion={annotation_guideline_delta?.version}
      headerText={header.text}
      subentryTexts={Object.fromEntries(
        Object.entries(subentries).map(([key, sub]) => [key, sub.text])
      )}
      onDataUpdate={onDataUpdate}
      workflowState={dialogState === "ner-review" ? "ner-review" : "ner-generate"}
      reviewVersionFromUrl={nerReviewVersionFromUrl}
      onWorkflowStateChange={(state, payload) => {
        onDialogStateChange?.(state, { nerVersion: payload?.reviewVersion });
      }}
    />

    </div>
    
  );
};

export default AnnotationField;
