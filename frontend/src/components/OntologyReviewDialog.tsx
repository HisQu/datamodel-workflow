import React, { useCallback, useEffect, useState } from "react";
import { XMarkIcon, ChevronRightIcon, ChevronDownIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import ConfirmDialog from "./ConfirmDialog";
import ReactMarkdown from "react-markdown";
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw';
import rehypeSlug from 'rehype-slug';
import rehypeAutolinkHeadings from 'rehype-autolink-headings';

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

interface OntologyReviewDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  version: string;
  annotationVersion: string;
  generatedData?: any;
  onRetry?: () => void;
  onSuccess?: () => void;
}

type TboxDiffClassStatus = "existing" | "new" | "changed";
type TboxDiffPropertyStatus = TboxDiffClassStatus | "removed";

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
  removed_properties: number;
}

interface TboxDiffData {
  ontology_version: string;
  classes: TboxDiffClass[];
  summary: TboxDiffSummary;
}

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

  const getStatusLabel = (status: TboxDiffPropertyStatus): string => {
    switch (status) {
      case "existing":
        return "bestehend";
      case "new":
        return "neu";
      case "changed":
        return "geaendert";
      case "removed":
        return "entfernt";
      default:
        return status;
    }
  };

  const getStatusClass = (status: TboxDiffPropertyStatus): string => {
    switch (status) {
      case "existing":
        return "text-green-800 border-green-200 bg-green-50";
      case "new":
        return "text-red-800 border-red-200 bg-red-50";
      case "changed":
      case "removed":
        return "text-blue-800 border-blue-200 bg-blue-50";
      default:
        return "text-gray-700 border-gray-200 bg-gray-50";
    }
  };

  const getStatusTextClass = (status: TboxDiffPropertyStatus): string => {
    switch (status) {
      case "existing":
        return "text-green-800";
      case "new":
        return "text-red-800";
      case "changed":
      case "removed":
        return "text-blue-800";
      default:
        return "text-gray-700";
    }
  };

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
          tbox: tboxOverride ?? "",
        }),
      });

      if (response.success && response.data) {
        setTboxDiff(response.data);
      } else {
        setTboxDiff(null);
        setTboxDiffError(response.error || response.message || "Diff konnte nicht berechnet werden.");
      }
    } catch (err) {
      setTboxDiff(null);
      setTboxDiffError(err instanceof Error ? err.message : "Diff konnte nicht berechnet werden.");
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
          annotation_version: annotationVersion,
          explanation: editedExplanation,
          tbox: editedTbox,
          abox: editedAbox,
        }),
      });

      if (response.success) {
        setSubmitResult({
          success: true,
          message: response.message || "Ontologie erfolgreich akzeptiert!",
        });
        if (onSuccess) onSuccess();
        onClose();
      } else {
        setSubmitResult({
          success: false,
          message: response.error || "Fehler beim Akzeptieren der Ontologie",
        });
      }
    } catch (err) {
      setSubmitResult({
        success: false,
        message: err instanceof Error ? err.message : "Ein Fehler ist aufgetreten",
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
          message: response.message || "Ontologie verworfen!",
        });
        onClose();
      } else {
        setSubmitResult({
          success: false,
          message: response.error || "Fehler beim Verwerfen der Ontologie",
        });
      }
    } catch (err) {
      setSubmitResult({
        success: false,
        message: err instanceof Error ? err.message : "Ein Fehler ist aufgetreten",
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
          message: "Fehler beim Löschen der Ontologie vor Neuversuch. Bitte versuchen Sie es erneut.",
        });
      }
    } catch (err) {
      setSubmitResult({
        success: false,
        message: err instanceof Error ? err.message : "Ein Fehler ist während des erneuten Ontologisierens aufgetreten",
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
              Überprüfe generierte Ontologie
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
                  <p className="text-sm font-medium text-red-800">Fehler beim Laden</p>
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
                        Debugging: Generierte Prompts
                      </div>
                      <span className="text-xs text-gray-500 font-normal">
                        System & User Instructions
                      </span>
                    </button>
                    
                    {showPrompts && (
                      <div className="bg-gray-50 p-4 overflow-x-auto border-t border-gray-200">
                        <div className="mb-6">
                          <h4 className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-2 border-b border-gray-200 pb-1">
                            System Prompt
                          </h4>
                          <article className="prose prose-sm w-full max-w-none text-xs">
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
                            Instruction Prompt (User)
                          </h4>
                          <article className="prose prose-sm w-full max-w-none text-xs">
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
                    <h3 className="text-sm font-semibold text-gray-900">Erklärung</h3>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setEditExplanation(!editExplanation);
                      }}
                      disabled={submitting}
                      className="text-xs text-blue-600 hover:text-blue-800 disabled:text-gray-400"
                    >
                      {editExplanation ? "Fertig" : "Bearbeiten"}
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
                        <article className="prose prose-sm w-full max-w-none break-word max-h-[65vh] overflow-y-auto">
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
                    <h3 className="text-sm font-semibold text-gray-900">TBOX (Schema)</h3>
                    <div className="flex items-center gap-3">
                          <button
                        onClick={(e) => {
                          e.stopPropagation();
                          void fetchTboxDiff(editedTbox);
                        }}
                        disabled={submitting || tboxDiffLoading}
                        className="text-xs text-blue-700 hover:text-blue-900 disabled:text-gray-400"
                        title="Diff gegen Basis-Ontologie neu berechnen"
                      >
                        {tboxDiffLoading ? "Diff..." : "Diff aktualisieren"}
                      </button>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditTbox(!editTbox);
                        }}
                        disabled={submitting}
                        className="text-xs text-blue-600 hover:text-blue-800 disabled:text-gray-400"
                      >
                        {editTbox ? "Fertig" : "Bearbeiten"}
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
                        <div className="font-mono text-xs text-gray-700 whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 max-h-[65vh] overflow-y-auto">
                          {editedTbox}
                        </div>
                      )}

                      <div className="mt-4 border border-gray-200 rounded-md bg-white">
                        <div className="px-3 py-2 border-b border-gray-200 bg-gray-50">
                          <div className="text-xs font-semibold text-gray-900">
                            TBox-Diff gegen Ontologie v{tboxDiff?.ontology_version || version}
                          </div>
                          {tboxDiff && (
                            <div className="mt-1 flex flex-wrap gap-2 text-[11px] text-gray-700">
                              <span>Klassen neu: {tboxDiff.summary.new_classes}</span>
                              <span>Klassen geaendert: {tboxDiff.summary.changed_classes}</span>
                              <span>Klassen bestehend: {tboxDiff.summary.existing_classes}</span>
                              <span>Properties neu: {tboxDiff.summary.new_properties}</span>
                              <span>Properties bestehend: {tboxDiff.summary.existing_properties}</span>
                              <span>Properties entfernt: {tboxDiff.summary.removed_properties}</span>
                            </div>
                          )}
                        </div>

                        <div className="max-h-64 overflow-y-auto p-3 space-y-2">
                          {tboxDiffLoading && (
                            <p className="text-xs text-gray-600">Diff wird berechnet...</p>
                          )}

                          {!tboxDiffLoading && tboxDiffError && (
                            <p className="text-xs text-red-700">{tboxDiffError}</p>
                          )}

                          {!tboxDiffLoading && !tboxDiffError && tboxDiff && tboxDiff.classes.length === 0 && (
                            <p className="text-xs text-gray-600">Keine Klassen im TBox-Diff erkannt.</p>
                          )}

                          {!tboxDiffLoading &&
                            !tboxDiffError &&
                            tboxDiff &&
                            tboxDiff.classes.map((classItem) => (
                              <div
                                key={classItem.class_iri}
                                className={`rounded-md border p-2 ${getStatusClass(classItem.status)}`}
                              >
                                <div className="flex items-center justify-between gap-2">
                                  <span className="font-mono text-xs break-all">{classItem.class_label}</span>
                                  <span className="text-[11px] font-semibold uppercase">
                                    {getStatusLabel(classItem.status)}
                                  </span>
                                </div>

                                {classItem.properties.length > 0 && (
                                  <div className="mt-2 space-y-1">
                                    {classItem.properties.map((propItem) => (
                                      <div
                                        key={`${classItem.class_iri}-${propItem.property_iri}-${propItem.status}`}
                                        className={`font-mono text-xs ${getStatusTextClass(propItem.status)}`}
                                      >
                                        {propItem.property_label} ({getStatusLabel(propItem.status)})
                                      </div>
                                    ))}
                                  </div>
                                )}
                              </div>
                            ))}
                        </div>
                      </div>
                    </div>
                  )}
                </div>

                {/* ABOX Section */}
                <div className="border border-gray-200 rounded-lg">
                  <div
                    className="flex items-center justify-between p-4 bg-gray-50 cursor-pointer hover:bg-gray-100"
                    onClick={() => toggleSection("abox")}
                  >
                    <h3 className="text-sm font-semibold text-gray-900">ABOX (Instances)</h3>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setEditAbox(!editAbox);
                      }}
                      disabled={submitting}
                      className="text-xs text-blue-600 hover:text-blue-800 disabled:text-gray-400"
                    >
                      {editAbox ? "Fertig" : "Bearbeiten"}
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
                  {submitResult.success ? "Erfolg!" : "Fehler!"}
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
              Abbrechen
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
                  Verwerfen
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
                  Wiederholen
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
                  {submitting ? "Akzeptiere..." : "Akzeptieren"}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Confirm Reject Dialog */}
      <ConfirmDialog
        isOpen={confirmDialogOpen}
        title="Ontologie verwerfen"
        message="Sind Sie sicher, dass diese Ontologie verworfen werden soll? Dieser Vorgang kann nicht rückgängig gemacht werden."
        confirmText="Verwerfen"
        cancelText="Abbrechen"
        isDangerous={true}
        onConfirm={handleConfirmReject}
        onCancel={() => setConfirmDialogOpen(false)}
        isLoading={submitting}
      />
    </>
  );
};

export default OntologyReviewDialog;
