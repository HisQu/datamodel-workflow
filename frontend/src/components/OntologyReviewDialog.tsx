import React, { useCallback, useEffect, useMemo, useState } from "react";
import { XMarkIcon, ChevronRightIcon, ChevronDownIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import ConfirmDialog from "./ConfirmDialog";
import ReactMarkdown from "react-markdown";
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw';
import rehypeSlug from 'rehype-slug';
import rehypeAutolinkHeadings from 'rehype-autolink-headings';
import { OntologyGeneratedData } from "../types/ontologyContracts";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname) ? "http://localhost:8000" : "";

interface OntologyReviewDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  version: string;
  annotationVersion?: string;
  generatedData?: OntologyGeneratedData | null;
  onRetry?: () => void;
  onSuccess?: () => void;
}

type TboxDiffClassStatus = "existing" | "new" | "changed";
type TboxDiffPropertyStatus = TboxDiffClassStatus;

interface TboxDiffProperty {
  property_iri: string;
  property_label: string;
  status: TboxDiffPropertyStatus;
}

interface TboxDiffClass {
  class_iri: string;
  class_label: string;
  status: TboxDiffClassStatus;
  properties: TboxDiffProperty[];
}

interface TboxDiffSummary {
  new_classes: number;
  existing_classes: number;
  changed_classes: number;
  new_properties: number;
  existing_properties: number;
}

interface TboxDiffData {
  ontology_version: string;
  classes: TboxDiffClass[];
  summary: TboxDiffSummary;
}

interface TboxLineMatcher {
  status: TboxDiffPropertyStatus;
  tokens: string[];
}

const toLocalName = (iri: string): string => {
  const hashIndex = iri.lastIndexOf("#");
  const slashIndex = iri.lastIndexOf("/");
  const cutIndex = Math.max(hashIndex, slashIndex);
  return cutIndex >= 0 ? iri.slice(cutIndex + 1) : iri;
};

const toMatcherTokens = (label: string, iri: string): string[] => {
  const localName = toLocalName(iri);
  const rawTokens = [
    label,
    iri,
    `<${iri}>`,
    localName,
    `:${localName}`,
  ];
  return Array.from(
    new Set(
      rawTokens
        .map((token) => token.trim().toLowerCase())
        .filter((token) => token.length > 1)
    )
  );
};

const formatTboxDiffErrorMessage = (rawMessage?: string): string => {
  const message = (rawMessage || "").trim();
  const lowered = message.toLowerCase();

  if (!message) {
    return "Diff konnte nicht berechnet werden.";
  }
  if (lowered.includes("candidate tbox is empty")) {
    return "Die TBox ist leer. Bitte Inhalt eintragen, um den Diff zu berechnen.";
  }
  if (lowered.includes("prefix \":\" not bound")) {
    return "Die TBox nutzt ':' ohne gueltiges Prefix. Bitte Prefix-Block pruefen.";
  }
  if (lowered.includes("invalid candidate tbox turtle content")) {
    return "Die TBox ist syntaktisch ungueltig (Turtle). Bitte Syntax und Prefixe pruefen.";
  }

  return message;
};

const OntologyReviewDialog: React.FC<OntologyReviewDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  version,
  annotationVersion,
  generatedData,
  onRetry,
  onSuccess,
}) => {
  const { fetchJSON } = useAuth();
  const { t } = useTranslation();

  const [editedExplanation, setEditedExplanation] = useState("");
  const [editedTbox, setEditedTbox] = useState("");
  const [editedAbox, setEditedAbox] = useState("");

  // State for the prompt display
  const [showPrompts, setShowPrompts] = useState(false);

  // Edit mode states
  const [editExplanation, setEditExplanation] = useState(false);
  const [editTbox, setEditTbox] = useState(false);
  const [editAbox, setEditAbox] = useState(false);

  const [expandedSections, setExpandedSections] = useState({
    explanation: true,
    tbox: false,
    abox: false,
  });

  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState<{ success: boolean; message: string } | null>(null);
  const [confirmDialogOpen, setConfirmDialogOpen] = useState(false);
  const [tboxDiff, setTboxDiff] = useState<TboxDiffData | null>(null);
  const [tboxDiffLoading, setTboxDiffLoading] = useState(false);
  const [tboxDiffError, setTboxDiffError] = useState<string | null>(null);
  const [reviewLoadError, setReviewLoadError] = useState<string | null>(null);

  const getLineStatusClass = (status: TboxDiffPropertyStatus | null): string => {
    switch (status) {
      case "existing":
        return "text-green-900 bg-green-100/60";
      case "new":
        return "text-red-900 bg-red-100/60";
      case "changed":
        return "text-blue-900 bg-blue-100/60";
      default:
        return "text-gray-700";
    }
  };

  const tboxLineMatchers = useMemo<TboxLineMatcher[]>(() => {
    if (!tboxDiff) {
      return [];
    }

    const matchers: TboxLineMatcher[] = [];

    for (const classItem of tboxDiff.classes) {
      matchers.push({
        status: classItem.status,
        tokens: toMatcherTokens(classItem.class_label, classItem.class_iri),
      });

      for (const propItem of classItem.properties) {
        matchers.push({
          status: propItem.status,
          tokens: toMatcherTokens(propItem.property_label, propItem.property_iri),
        });
      }
    }

    return matchers;
  }, [tboxDiff]);

  const getLineStatus = useCallback(
    (line: string): TboxDiffPropertyStatus | null => {
      const loweredLine = line.toLowerCase();
      if (!loweredLine.trim()) {
        return null;
      }

      const priority: Record<TboxDiffPropertyStatus, number> = {
        existing: 1,
        changed: 2,
        new: 3,
      };

      let selectedStatus: TboxDiffPropertyStatus | null = null;
      let selectedPriority = 0;

      for (const matcher of tboxLineMatchers) {
        const matchesLine = matcher.tokens.some((token) => loweredLine.includes(token));
        if (!matchesLine) {
          continue;
        }

        const matcherPriority = priority[matcher.status];
        if (matcherPriority > selectedPriority) {
          selectedStatus = matcher.status;
          selectedPriority = matcherPriority;
        }
      }

      return selectedStatus;
    },
    [tboxLineMatchers]
  );

  const fetchTboxDiff = useCallback(async (tboxOverride?: string) => {
    try {
      setTboxDiffLoading(true);
      setTboxDiffError(null);
      const response = await fetchJSON(`${API_BASE}/api/ontology/tbox-diff`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          version: version,
          ontology_version: version,
          tbox: tboxOverride || "",
        }),
      });

      if (response.success && response.data) {
        setTboxDiff(response.data);
      } else {
        setTboxDiffError(
          formatTboxDiffErrorMessage(response.error || response.message || "Diff konnte nicht berechnet werden.")
        );
      }
    } catch (err) {
      setTboxDiffError(
        formatTboxDiffErrorMessage(
          err instanceof Error ? err.message : "Diff konnte nicht berechnet werden."
        )
      );
    } finally {
      setTboxDiffLoading(false);
    }
  }, [fetchJSON, regestId, version]);

  const fetchOntologyData = useCallback(async () => {
    try {
      setReviewLoadError(null);
      setSubmitResult(null);
      const response = await fetchJSON(`${API_BASE}/api/ontology/review`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          version: version,
        }),
      });

      if (response.success && response.data) {
        const loadedTbox = response.data.tbox || "";
        setEditedExplanation(response.data.explanation || "");
        setEditedTbox(loadedTbox);
        setEditedAbox(response.data.abox || "");

        setEditExplanation(false);
        setEditTbox(false);
        setEditAbox(false);
        setSubmitResult(null);
        await fetchTboxDiff(loadedTbox);
        return;
      }

      setEditedExplanation("");
      setEditedTbox("");
      setEditedAbox("");
      setTboxDiff(null);
      setTboxDiffError(null);
      setReviewLoadError(response.error || response.message || "Ontologie-Reviewdaten konnten nicht geladen werden.");
    } catch (err) {
      setEditedExplanation("");
      setEditedTbox("");
      setEditedAbox("");
      setTboxDiff(null);
      setTboxDiffError(null);
      setReviewLoadError(
        err instanceof Error ? err.message : "Ontologie-Reviewdaten konnten nicht geladen werden."
      );
    }
  }, [fetchJSON, regestId, version, fetchTboxDiff]);

  useEffect(() => {
    if (isOpen) {
      void fetchOntologyData();
    }
  }, [isOpen, fetchOntologyData]);

  const toggleSection = (section: "explanation" | "tbox" | "abox") => {
    setExpandedSections((prev) => ({
      ...prev,
      [section]: !prev[section],
    }));
  };

  const handleAccept = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);

      const response = await fetchJSON(`${API_BASE}/api/ontology/accept`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          version: version,
          annotation_version: annotationVersion || null,
          explanation: editedExplanation,
          tbox: editedTbox,
          abox: editedAbox,
        }),
      });

      if (response.success) {
        setSubmitResult({
          success: true,
          message: response.message || t("ontologyReview.accept.success"),
        });
        if (onSuccess) onSuccess();
        onClose();
      } else {
        setSubmitResult({
          success: false,
          message: response.error || t("ontologyReview.accept.failed"),
        });
      }
    } catch (err) {
      setSubmitResult({
        success: false,
        message: err instanceof Error ? err.message : t("ontologyReview.errors.unknown"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleReject = () => {
    setConfirmDialogOpen(true);
  };

  const handleConfirmReject = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);
      setConfirmDialogOpen(false);

      const response = await fetchJSON(`${API_BASE}/api/ontology/reject`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          version: version,
        }),
      });

      if (response.success) {
        setSubmitResult({
          success: true,
          message: response.message || t("ontologyReview.reject.success"),
        });
        onClose();
      } else {
        setSubmitResult({
          success: false,
          message: response.error || t("ontologyReview.reject.failed"),
        });
      }
    } catch (err) {
      setSubmitResult({
        success: false,
        message: err instanceof Error ? err.message : t("ontologyReview.errors.unknown"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = async () => {
    try {
      setSubmitting(true);
      // Delete the current ontology before retrying
      const response = await fetchJSON(`${API_BASE}/api/ontology/reject`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          version: version,
        }),
      });

      if (response.success) {
        if (onRetry) {
          onRetry();
          onClose();
        }
      } else {
        setSubmitResult({
          success: false,
          message: t("ontologyReview.retry.deleteFailed"),
        });
      }
    } catch (err) {
      setSubmitResult({
        success: false,
        message: err instanceof Error ? err.message : t("ontologyReview.retry.failed"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  // Cleanup function for when dialog is closed without action
  const cleanupOnClose = async () => {
    try {
      await fetchJSON(`${API_BASE}/api/ontology/reject`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          version: version,
        }),
      });
      console.log("Cleaned up orphaned ontology on dialog close");
    } catch (err) {
      console.error("Failed to cleanup ontology on close:", err);
    }
  };

  const handleCloseWithCleanup = async () => {
    await cleanupOnClose();
    onClose();
  };

  if (!isOpen) return null;

  return (
    <>
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
        <div className="w-full max-w-4xl max-h-[90vh] flex flex-col rounded-lg bg-white shadow-lg">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
            <h2 className="text-lg font-semibold text-gray-800">
              {t("ontologyReview.title")}
            </h2>
            <button
              onClick={onClose}
              disabled={submitting}
              className="rounded-md p-2 text-gray-400 hover:text-gray-500"
            >
              <XMarkIcon className="h-6 w-6" />
            </button>
          </div>

          {/* Content */}
          <div className="flex-1 overflow-y-auto px-6 py-4 space-y-6">
              {reviewLoadError && (
                <div className="p-4 rounded-md bg-red-50 border border-red-200">
                  <p className="text-sm font-medium text-red-800">{t("ontologyReview.loadErrorTitle")}</p>
                  <p className="mt-1 text-sm text-red-700">{reviewLoadError}</p>
                </div>
              )}
              <>
                {/* prompt section for showing the prompt to the user, potentially for debugging */}
                {generatedData?.prompts && (
                  <div className="border border-gray-200 rounded-lg overflow-hidden mb-4">
                    <button
                      onClick={() => setShowPrompts(!showPrompts)}
                      className="w-full flex items-center justify-between p-3 bg-gray-100 hover:bg-gray-200 transition-colors text-left"
                    >
                      <div className="flex items-center gap-2 text-sm font-semibold text-gray-700">
                        {showPrompts ? (
                          <ChevronDownIcon className="h-4 w-4" />
                        ) : (
                          <ChevronRightIcon className="h-4 w-4" />
                        )}
                        {t("ontologyReview.debugPrompts")}
                      </div>
                      <span className="text-xs text-gray-500 font-normal">
                        {t("ontologyReview.systemUserInstructions")}
                      </span>
                    </button>
                    
                    {showPrompts && (
                      <div className="bg-gray-50 p-4 border-t border-gray-200">
                        <div className="mb-6">
                          <h4 className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-2 border-b border-gray-200 pb-1">
                            {t("ontologyReview.systemPrompt")}
                          </h4>
                          <article className="prose prose-sm w-full max-w-none text-xs break-words rounded border border-gray-200 bg-white p-3 max-h-[65vh] overflow-y-auto overflow-x-auto">
                            <ReactMarkdown
                              remarkPlugins={[remarkGfm]}
                              rehypePlugins={[
                                rehypeRaw,
                                rehypeSlug,
                                [rehypeAutolinkHeadings, { behavior: 'wrap' }],
                              ]}
                            >
                              {generatedData.prompts.system || ""}
                            </ReactMarkdown>
                          </article>
                        </div>
                        <div>
                          <h4 className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-2 border-b border-gray-200 pb-1">
                            {t("ontologyReview.userPrompt")}
                          </h4>
                          <article className="prose prose-sm w-full max-w-none text-xs break-words rounded border border-gray-200 bg-white p-3 max-h-[65vh] overflow-y-auto overflow-x-auto">
                            <ReactMarkdown
                              remarkPlugins={[remarkGfm]}
                              rehypePlugins={[
                                rehypeRaw,
                                rehypeSlug,
                                [rehypeAutolinkHeadings, { behavior: 'wrap' }],
                              ]}
                            >
                              {generatedData.prompts.user || ""}
                            </ReactMarkdown>
                          </article>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Explanation Section */}
                <div className="border border-gray-200 rounded-lg">
                  <div
                    className="flex items-center justify-between p-4 bg-gray-50 cursor-pointer hover:bg-gray-100"
                    onClick={() => toggleSection("explanation")}
                  >
                    <h3 className="text-sm font-semibold text-gray-900">{t("ontologyReview.explanation")}</h3>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setEditExplanation(!editExplanation);
                      }}
                      disabled={submitting}
                      className="text-xs text-blue-600 hover:text-blue-800 disabled:text-gray-400"
                    >
                      {editExplanation ? t("ontologyReview.done") : t("ontologyReview.edit")}
                    </button>
                  </div>
                  {expandedSections.explanation && (
                    <div className="p-4 border-t border-gray-200">
                      {editExplanation ? (
                        <textarea
                          value={editedExplanation}
                          onChange={(e) => setEditedExplanation(e.target.value)}
                          disabled={submitting}
                          className="w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 h-[65vh]"
                        />
                      ) : (
                        <article className="prose prose-sm w-full max-w-none break-words max-h-[65vh] overflow-y-auto overflow-x-auto">
                          <ReactMarkdown
                            remarkPlugins={[remarkGfm]}
                            rehypePlugins={[
                              rehypeRaw,
                              rehypeSlug,
                              [rehypeAutolinkHeadings, { behavior: 'wrap' }],
                            ]}
                          >
                            {editedExplanation || ""}
                          </ReactMarkdown>
                        </article>
                      )}
                    </div>
                  )}
                </div>

                {/* TBOX Section */}
                <div className="border border-gray-200 rounded-lg">
                  <div
                    className="flex items-center justify-between p-4 bg-gray-50 cursor-pointer hover:bg-gray-100"
                    onClick={() => toggleSection("tbox")}
                  >
                    <h3 className="text-sm font-semibold text-gray-900">{t("ontologyReview.tboxSchema")}</h3>
                    <div className="flex items-center gap-3">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          const nextEdit = !editTbox;
                          setEditTbox(nextEdit);
                          if (!nextEdit) {
                            void fetchTboxDiff(editedTbox);
                          }
                        }}
                        disabled={submitting}
                        className="text-xs text-blue-600 hover:text-blue-800 disabled:text-gray-400"
                      >
                        {editTbox ? t("ontologyReview.done") : t("ontologyReview.edit")}
                      </button>
                    </div>
                  </div>
                  {expandedSections.tbox && (
                    <div className="p-4 border-t border-gray-200">
                      {editTbox ? (
                        <textarea
                          value={editedTbox}
                          onChange={(e) => setEditedTbox(e.target.value)}
                          disabled={submitting}
                          className="w-full font-mono rounded-md border-gray-300 py-2 px-3 text-xs focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 h-[65vh]"
                        />
                      ) : (
                        <div>
                          <p className="mb-2 text-[11px] font-semibold text-gray-700">
                            {t("ontologyReview.tboxDiffAgainst", {
                              version: tboxDiff?.ontology_version || version,
                            })}
                          </p>
                          <div className="mb-2">
                            <button
                              type="button"
                              onClick={() => void fetchTboxDiff(editedTbox)}
                              disabled={submitting || tboxDiffLoading}
                              className="rounded border border-gray-300 bg-white px-2 py-1 text-[11px] text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-60"
                            >
                              {t("ontologyReview.recalculateDiff")}
                            </button>
                          </div>
                          <div className="mb-2 flex flex-wrap items-center gap-3 text-[11px]">
                            <span className="rounded border border-green-300 bg-green-100/60 px-2 py-0.5 text-green-900">
                              {t("ontologyReview.legend.existing")}
                            </span>
                            <span className="rounded border border-blue-300 bg-blue-100/60 px-2 py-0.5 text-blue-900">
                              {t("ontologyReview.legend.changed")}
                            </span>
                            <span className="rounded border border-red-300 bg-red-100/60 px-2 py-0.5 text-red-900">
                              {t("ontologyReview.legend.new")}
                            </span>
                            {tboxDiff && (
                              <>
                                <span className="text-gray-700">{t("ontologyReview.summary.newClasses", { count: tboxDiff.summary.new_classes })}</span>
                                <span className="text-gray-700">{t("ontologyReview.summary.changedClasses", { count: tboxDiff.summary.changed_classes })}</span>
                                <span className="text-gray-700">{t("ontologyReview.summary.existingClasses", { count: tboxDiff.summary.existing_classes })}</span>
                                <span className="text-gray-700">{t("ontologyReview.summary.newProperties", { count: tboxDiff.summary.new_properties })}</span>
                                <span className="text-gray-700">{t("ontologyReview.summary.existingProperties", { count: tboxDiff.summary.existing_properties })}</span>
                              </>
                            )}
                          </div>

                          {tboxDiffLoading && (
                            <p className="mb-2 text-xs text-gray-600">{t("ontologyReview.diffCalculating")}</p>
                          )}
                          {!tboxDiffLoading && tboxDiffError && (
                            <p className="mb-2 text-xs text-red-700">{tboxDiffError}</p>
                          )}

                          <div className="font-mono text-xs bg-gray-50 p-3 rounded border border-gray-200 max-h-[65vh] overflow-y-auto">
                            {editedTbox.split(/\r?\n/).map((line, index) => {
                              const lineStatus = getLineStatus(line);
                              return (
                                <div
                                  key={`${index}-${line.length}`}
                                  className={`whitespace-pre-wrap rounded px-1 ${getLineStatusClass(lineStatus)}`}
                                >
                                  {line || " "}
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* ABOX Section */}
                <div className="border border-gray-200 rounded-lg">
                  <div
                    className="flex items-center justify-between p-4 bg-gray-50 cursor-pointer hover:bg-gray-100"
                    onClick={() => toggleSection("abox")}
                  >
                    <h3 className="text-sm font-semibold text-gray-900">{t("ontologyReview.aboxInstances")}</h3>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setEditAbox(!editAbox);
                      }}
                      disabled={submitting}
                      className="text-xs text-blue-600 hover:text-blue-800 disabled:text-gray-400"
                    >
                      {editAbox ? t("ontologyReview.done") : t("ontologyReview.edit")}
                    </button>
                  </div>
                  {expandedSections.abox && (
                    <div className="p-4 border-t border-gray-200">
                      {editAbox ? (
                        <textarea
                          value={editedAbox}
                          onChange={(e) => setEditedAbox(e.target.value)}
                          disabled={submitting}
                          className="w-full font-mono rounded-md border-gray-300 py-2 px-3 text-xs focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 h-[65vh]"
                        />
                      ) : (
                        <div className="font-mono text-xs text-gray-700 whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 max-h-[65vh] overflow-y-auto">
                          {editedAbox}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </>

            {/* Submit Result */}
            {submitResult && (
              <div
                className={`p-4 rounded-md ${
                  submitResult.success
                    ? "bg-green-50 border border-green-200"
                    : "bg-red-50 border border-red-200"
                }`}
              >
                <p
                  className={`text-sm font-medium ${
                    submitResult.success ? "text-green-800" : "text-red-800"
                  }`}
                >
                  {submitResult.success ? t("ontologyReview.result.success") : t("ontologyReview.result.error")}
                </p>
                <p
                  className={`mt-1 text-sm ${
                    submitResult.success ? "text-green-700" : "text-red-700"
                  }`}
                >
                  {submitResult.message}
                </p>
              </div>
            )}
          </div>

          {/* Footer */}
          <div className="flex justify-between items-center border-t border-gray-200 px-6 py-4 bg-gray-50">
            <button
              onClick={handleCloseWithCleanup}
              disabled={submitting}
              className={`rounded-md px-4 py-2 text-sm font-medium ${
                submitting
                  ? "bg-gray-300 text-gray-500 cursor-not-allowed"
                  : "border border-gray-300 text-gray-700 bg-white hover:bg-gray-50"
              }`}
            >
              {t("common.cancel")}
            </button>
            {!submitResult && (
              <div className="flex space-x-3">
                <button
                  onClick={handleReject}
                  disabled={submitting}
                  className={`rounded-md px-4 py-2 text-sm font-medium ${
                    submitting
                      ? "bg-gray-300 text-gray-500 cursor-not-allowed"
                      : "border border-red-300 text-red-700 bg-white hover:bg-red-50"
                  }`}
                >
                  {t("ontologyReview.reject.action")}
                </button>
                <button
                  onClick={handleRetry}
                  disabled={submitting}
                  className={`rounded-md px-4 py-2 text-sm font-medium ${
                    submitting
                      ? "bg-gray-300 text-gray-500 cursor-not-allowed"
                      : "border border-gray-300 text-gray-700 bg-white hover:bg-gray-50"
                  }`}
                >
                  {t("ontologyReview.retry.action")}
                </button>
                <button
                  onClick={handleAccept}
                  disabled={submitting}
                  className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
                    submitting
                      ? "bg-gray-400 cursor-not-allowed"
                      : "bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
                  }`}
                >
                  {submitting ? t("ontologyReview.accept.pending") : t("ontologyReview.accept.action")}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Confirm Reject Dialog */}
      <ConfirmDialog
        isOpen={confirmDialogOpen}
        title={t("ontologyReview.confirmRejectTitle")}
        message={t("ontologyReview.confirmRejectMessage")}
        confirmText={t("ontologyReview.reject.action")}
        cancelText={t("common.cancel")}
        isDangerous={true}
        onConfirm={handleConfirmReject}
        onCancel={() => setConfirmDialogOpen(false)}
        isLoading={submitting}
      />
    </>
  );
};

export default OntologyReviewDialog;
