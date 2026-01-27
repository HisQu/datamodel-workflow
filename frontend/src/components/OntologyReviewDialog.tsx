import React, { useState, useEffect } from "react";
import { XMarkIcon, ChevronRightIcon, ChevronDownIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import ConfirmDialog from "./ConfirmDialog";
import { calculateNextVersion, formatVersionWithoutPrefix } from "../utils/versionUtils";
import VersionBumpDialog from "./VersionBump";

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

  // State for original and edited content
  const [originalExplanation, setOriginalExplanation] = useState("");
  const [originalTbox, setOriginalTbox] = useState("");
  const [originalAbox, setOriginalAbox] = useState("");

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
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Merge flow states
  const [mergeResult, setMergeResult] = useState<{
    merged_ttl: string;
    merge_metadata: any;
    current_version: string;
  } | null>(null);
  const [showMergePreview, setShowMergePreview] = useState(false);
  const [versionBumpDialogOpen, setVersionBumpDialogOpen] = useState(false);

  const fetchOntologyData = async () => {
    try {
      setLoading(true);
      setError(null);
      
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
        setOriginalExplanation(response.data.explanation || "");
        setOriginalTbox(response.data.tbox || "");
        setOriginalAbox(response.data.abox || "");

        setEditedExplanation(response.data.explanation || "");
        setEditedTbox(response.data.tbox || "");
        setEditedAbox(response.data.abox || "");

        setEditExplanation(false);
        setEditTbox(false);
        setEditAbox(false);
        setSubmitResult(null);
      } else {
        setError(response.error || "Failed to fetch ontology data");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "An error occurred");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchOntologyData();
    }
  }, [isOpen, regestId, version]);

  const toggleSection = (section: "explanation" | "tbox" | "abox") => {
    setExpandedSections((prev) => ({
      ...prev,
      [section]: !prev[section],
    }));
  };

  const [pendingPublishData, setPendingPublishData] = useState<{
    explanation: string;
    tbox: string;
    abox: string;
  } | null>(null);

  const handleMerge = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);

      // Store the edited content for later publish
      setPendingPublishData({
        explanation: editedExplanation,
        tbox: editedTbox,
        abox: editedAbox,
      });

      const response = await fetchJSON(`${API_BASE}/api/ontology/merge`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          tbox: editedTbox,
          ontology_version: version,
        }),
      });

      if (response.success) {
        setMergeResult({
          merged_ttl: response.merged_ttl,
          merge_metadata: response.merge_metadata,
          current_version: response.current_version,
        });
        setShowMergePreview(true);
        setSubmitResult({
          success: true,
          message: "Ontologie erfolgreich gemerged! Überprüfen Sie das Ergebnis und veröffentlichen Sie es.",
        });
      } else {
        setSubmitResult({
          success: false,
          message: response.error || "Fehler beim Mergen der Ontologie",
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

  const handlePublish = () => {
    setVersionBumpDialogOpen(true);
  };

  const handleVersionBumpSubmit = async (versionType: 'major' | 'minor' | 'patch', commitMessage: string) => {
    if (!mergeResult || !pendingPublishData) return;

    try {
      setSubmitting(true);
      const nextVersion = formatVersionWithoutPrefix(calculateNextVersion(mergeResult.current_version, versionType));

      //Publish to GitHub
      const gitResponse = await fetchJSON(`${API_BASE}/api/ontology/publish_to_git_debug`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          merged_ttl: mergeResult.merged_ttl,
          new_version: nextVersion,
          changelog_entry: commitMessage,
          version_type: versionType,
        }),
      });

      if (!gitResponse.success) {
        setSubmitResult({
          success: false,
          message: gitResponse.error || "Fehler beim Veröffentlichen auf GitHub",
        });
        return;
      }

      //Update database
      const dbResponse = await fetchJSON(`${API_BASE}/api/ontology/update_db`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          old_version: version,  // Placeholder version from generation
          new_version: nextVersion,
          annotation_version: annotationVersion,
          explanation: pendingPublishData.explanation,
          tbox: pendingPublishData.tbox,
          abox: pendingPublishData.abox,
        }),
      });

      if (dbResponse.success) {
        setVersionBumpDialogOpen(false);
        setSubmitResult({
          success: true,
          message: `Ontologie und Richtlinien erfolgreich als Version ${nextVersion} veröffentlicht!`,
        });
        if (onSuccess) onSuccess();
        onClose();
      } else {
        setSubmitResult({
          success: false,
          message: dbResponse.error || "GitHub erfolgreich, aber Datenbankaktualisierung fehlgeschlagen",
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

  const handleCancelAfterMerge = async () => {
    try {
      setSubmitting(true);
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
          message: "Vorgang abgebrochen. Die Ontologie wurde nicht veröffentlicht.",
        });
        onClose();
      } else {
        setSubmitResult({
          success: false,
          message: "Fehler beim Abbrechen. Bitte versuchen Sie es erneut.",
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
            {/* Show merge preview if available */}
            {showMergePreview && mergeResult ? (
              <>
                {/* Merge Metadata */}
                <div className="bg-blue-50 border border-blue-200 rounded-md p-4">
                  <h3 className="text-sm font-semibold text-blue-800 mb-2">Merge-Informationen</h3>
                  <div className="text-sm text-blue-700">
                    <p><strong>Aktuelle Version:</strong> {mergeResult.current_version}</p>
                    <p><strong>Merge-Status:</strong> {mergeResult.merge_metadata?.merged ? "Erfolgreich gemerged" : "Unverändert (NOOP)"}</p>
                    {mergeResult.merge_metadata?.reason && (
                      <p><strong>Hinweis:</strong> {mergeResult.merge_metadata.reason}</p>
                    )}
                  </div>
                </div>

                {/* Merged TTL Preview */}
                <div className="border border-gray-200 rounded-lg">
                  <div className="p-4 bg-gray-50 border-b border-gray-200">
                    <h3 className="text-sm font-semibold text-gray-900">Merged TTL (Vorschau)</h3>
                  </div>
                  <div className="p-4">
                    <div className="font-mono text-xs text-gray-700 whitespace-pre-wrap bg-gray-50 p-3 rounded border border-gray-200 max-h-[40vh] overflow-y-auto">
                      {mergeResult.merged_ttl}
                    </div>
                  </div>
                </div>

                <div className="bg-yellow-50 border border-yellow-200 rounded-md p-4">
                  <p className="text-sm text-yellow-800">
                    <strong>Hinweis:</strong> Klicken Sie auf "Veröffentlichen", um die Ontologie und die automatisch generierten Richtlinien zu GitHub zu pushen.
                    Bei "Abbrechen" wird der Datenbankeintrag gelöscht und nichts veröffentlicht.
                  </p>
                </div>
              </>
            ) : (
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
                      <div className="bg-slate-900 p-4 overflow-x-auto border-t border-gray-300">
                        <div className="mb-6">
                          <h4 className="text-xs font-bold text-green-400 uppercase tracking-wider mb-2 border-b border-green-900/50 pb-1">
                            System Prompt
                          </h4>
                          <pre className="text-xs text-green-100 font-mono whitespace-pre-wrap leading-relaxed">
                            {generatedData.prompts.system}
                          </pre>
                        </div>
                        <div>
                          <h4 className="text-xs font-bold text-blue-400 uppercase tracking-wider mb-2 border-b border-blue-900/50 pb-1">
                            Instruction Prompt (User)
                          </h4>
                          <pre className="text-xs text-blue-100 font-mono whitespace-pre-wrap leading-relaxed">
                            {generatedData.prompts.user}
                          </pre>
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
                        <div className="text-sm text-gray-700 whitespace-pre-wrap max-h-[65vh] overflow-y-auto">
                          {editedExplanation}
                        </div>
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
            )}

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
            <div />
            {showMergePreview ? (
              // After merge
              <div className="flex space-x-3">
                <button
                  onClick={handleCancelAfterMerge}
                  disabled={submitting}
                  className={`rounded-md px-4 py-2 text-sm font-medium ${
                    submitting
                      ? "bg-gray-300 text-gray-500 cursor-not-allowed"
                      : "border border-gray-300 text-gray-700 bg-white hover:bg-gray-50"
                  }`}
                >
                  Abbrechen
                </button>
                <button
                  onClick={handlePublish}
                  disabled={submitting}
                  className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
                    submitting
                      ? "bg-gray-400 cursor-not-allowed"
                      : "bg-green-600 hover:bg-green-700 focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-2"
                  }`}
                >
                  {submitting ? "Veröffentliche..." : "Veröffentlichen"}
                </button>
              </div>
            ) : (
              // Before merge
              !submitResult && (
                <div className="flex space-x-3">
                  <button
                    onClick={handleReject}
                    disabled={submitting}
                    className={`rounded-md px-4 py-2 text-sm font-medium ${
                      submitting
                        ? "bg-gray-300 text-gray-500 cursor-not-allowed"
                        : "border border-gray-300 text-gray-700 bg-white hover:bg-gray-50"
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
                    onClick={handleMerge}
                    disabled={submitting}
                    className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
                      submitting
                        ? "bg-gray-400 cursor-not-allowed"
                        : "bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
                    }`}
                  >
                    {submitting ? "Merge..." : "Merge & Weiter"}
                  </button>
                </div>
              )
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

      {/* Version Bump Dialog */}
      <VersionBumpDialog
        isOpen={versionBumpDialogOpen}
        onClose={() => setVersionBumpDialogOpen(false)}
        onSubmit={handleVersionBumpSubmit}
        currentVersion={mergeResult?.current_version || "1.0.0"}
      />
    </>
  );
};

export default OntologyReviewDialog;