import React, { useState, useEffect, useCallback } from "react";
import { XMarkIcon, PencilIcon, TrashIcon, PlusIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import ConfirmDialog from "./ConfirmDialog";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname) ? "http://localhost:8000" : "";

interface Entity {
  type: string;
  value: string;
  id?: string; // temporary ID for new entities
  isNew?: boolean;
  isDeleted?: boolean;
}

interface SubentryEntity extends Entity {
  subentry_index?: number;
}

interface AnnotationReviewDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  guideline_version: string;
  onRetry?: () => void; // callback to go back to NER dialog
  onSuccess?: () => void;
  headerText?: string;
  subentryTexts?: Record<string, string>;
}

const AnnotationReviewDialog: React.FC<AnnotationReviewDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  guideline_version,
  onRetry,
  onSuccess,
  headerText,
  subentryTexts,
}) => {
  const { fetchJSON } = useAuth();
  const { t } = useTranslation();

  // State for annotation data
  const [headerEntities, setHeaderEntities] = useState<Entity[]>([]);
  const [subentryEntities, setSubentryEntities] = useState<Record<string, SubentryEntity[]>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState<{ success: boolean; message: string } | null>(null);


  // State for editing
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingType, setEditingType] = useState("");
  const [editingValue, setEditingValue] = useState("");

  // State for curration
  const [isCurated, setIsCurated] = useState(false);

  // Confirm dialog state
  const [confirmDialogOpen, setConfirmDialogOpen] = useState(false);

  const fetchAnnotations = useCallback( async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await fetchJSON(`${API_BASE}/api/ner/review`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          version: guideline_version,
        }),
      });

      if (response.success && response.data) {
        // Assign persistent IDs to header entities
        const headerWithIds = (response.data.header_entities || []).map(
            (entity: Entity, idx: number) => ({
            ...entity,
            id: entity.id || `header-${idx}`,
            })
        );
        setHeaderEntities(headerWithIds);
        
        // Transform subentry_entities list into Record grouped by subentry_index
        const subentryMap: Record<string, SubentryEntity[]> = {};
        if (Array.isArray(response.data.subentry_entities)) {
            response.data.subentry_entities.forEach((entity: SubentryEntity, idx: number) => {
            const subIdx = (entity.subentry_index || 0) + 1;
            const key = String(subIdx);
            if (!subentryMap[key]) {
                subentryMap[key] = [];
            }
            // Assign persistent ID to subentry entities
            subentryMap[key].push({
                ...entity,
                id: entity.id || `subentry-${key}-${idx}`, // Assign persistent ID
                });
            });
        }
        setSubentryEntities(subentryMap);
        // DEBUG
        // console.log("Subentry Map keys:", Object.keys(subentryMap));
        // console.log("Subentry Texts keys:", Object.keys(subentryTexts || {}));
      } else {
        setError(response.error || t("annotationReview.errors.fetchFailed"));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t("annotationReview.errors.unknown"));
    } finally {
      setLoading(false);
    }
  },  [regestId, guideline_version, fetchJSON, t]);

  // Fetch annotations on mount
  useEffect(() => {
    if (isOpen) {
      fetchAnnotations();
    }
  }, [isOpen, fetchAnnotations]);

  // generate unique temporary ID for new entities in
  // order to ensure proper identification during edits/deletions
  const generateId = () => `temp-${Date.now()}-${Math.random()}`;

  // Edit handlers
  const startEdit = (entity: Entity) => {
    setEditingId(entity.id || "");
    setEditingType(entity.type);
    setEditingValue(entity.value);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditingType("");
    setEditingValue("");
  };

  const saveEdit = (section: "header" | "subentry", subentryKey?: string) => {
    if (!editingType.trim() || !editingValue.trim()) {
      alert(t("annotationReview.errors.typeValueRequired"));
      return;
    }

    if (section === "header") {
      setHeaderEntities((prev) =>
        prev.map((e) =>
          e.id === editingId
            ? { ...e, type: editingType, value: editingValue }
            : e
        )
      );
    } else if (subentryKey) {
      setSubentryEntities((prev) => ({
        ...prev,
        [subentryKey]: prev[subentryKey].map((e) =>
          e.id === editingId
            ? { ...e, type: editingType, value: editingValue }
            : e
        ),
      }));
    }

    cancelEdit();
  };

  const deleteEntity = (section: "header" | "subentry", subentryKey?: string, entityId?: string) => {
    if (section === "header") {
      setHeaderEntities((prev) => prev.filter((e) => e.id !== entityId));
    } else if (subentryKey) {
      setSubentryEntities((prev) => ({
        ...prev,
        [subentryKey]: prev[subentryKey].filter((e) => e.id !== entityId),
      }));
    }
  };

  const addEntity = (section: "header" | "subentry", subentryKey?: string) => {
    const newEntity: Entity = {
      type: t("annotationReview.defaultEntityType"),
      value: t("annotationReview.defaultEntityValue"),
      id: `new-${generateId()}`,
      isNew: true,
    };

    if (section === "header") {
      setHeaderEntities((prev) => [...prev, newEntity]);
      startEdit(newEntity);
    } else if (subentryKey) {
      const subentryEntity: SubentryEntity = {
        ...newEntity,
        subentry_index: parseInt(subentryKey),
      };
      setSubentryEntities((prev) => ({
        ...prev,
        [subentryKey]: [...(prev[subentryKey] || []), subentryEntity],
      }));
      startEdit(subentryEntity);
    }
  };

  const handleAccept = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);

      // Prepare entities for submission
      const headerEntitiesToSubmit = headerEntities
        .filter((e) => !e.isDeleted)
        .map(({ id, isNew, isDeleted, ...rest }) => rest);

      const subentryEntitiesToSubmit = Object.entries(subentryEntities)
        .flatMap(([key, entities]) =>
          entities
            .filter((e) => !e.isDeleted)
            .map((e) => ({
              type: e.type,
              value: e.value,
              // UI keys are 1-based for readability; backend storage is 0-based.
              subentry_index: Math.max(parseInt(key) - 1, 0),
            }))
        );

      const response = await fetchJSON(`${API_BASE}/api/ner/accept`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          version: guideline_version,
          header_entities: headerEntitiesToSubmit,
          subentry_entities: subentryEntitiesToSubmit,
        }),
      });

      if (response.success) {
        setSubmitResult({
          success: true,
          message: response.message || t("annotationReview.accept.success"),
        });
        if (onSuccess) {
          onSuccess();
        } else {
          onClose();
        }
      } else {
        setSubmitResult({
          success: false,
          message: response.error || t("annotationReview.accept.failed"),
        });
      }
    } catch (err) {
      setSubmitResult({
        success: false,
        message: err instanceof Error ? err.message : t("annotationReview.errors.unknown"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleReject = async () => {
    setConfirmDialogOpen(true);
  };

  const handleConfirmReject = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);
      setConfirmDialogOpen(false);

      const response = await fetchJSON(`${API_BASE}/api/ner/reject`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          regest_id: regestId,
          version: guideline_version,
        }),
      });

      if (response.success) {
        // Mirror the accept flow: fully exit review + generation workflow.
        // Only closing this dialog can leave the parent NER dialog open.
        if (onSuccess) {
          onSuccess();
        } else {
          onClose();
        }
      } else {
        setSubmitResult({
          success: false,
          message: response.error || t("annotationReview.reject.failed"),
        });
      }
    } catch (err) {
      setSubmitResult({
        success: false,
        message: err instanceof Error ? err.message : t("annotationReview.errors.unknown"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = async () => {
    try {
        setSubmitting(true);
        // Delete the current annotation before retrying, otherwise we update 
        // an existing entry which will lead to an error (the error is intended behaviour)
        const response = await fetchJSON(`${API_BASE}/api/ner/reject`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            regest_id: regestId,
            version: guideline_version,
        }),
        });

        if (response.success) {
        // Close review dialog and call onRetry to go back to NER dialog
        if (onRetry) {
            onRetry();
            onClose();
        }
        } else {
        setSubmitResult({
            success: false,
            message: t("annotationReview.retry.deleteFailed"),
        });
        }
    } catch (err) {
        setSubmitResult({
        success: false,
        message: err instanceof Error ? err.message : t("annotationReview.retry.failed"),
        });
    } finally {
        setSubmitting(false);
    }
    };

    const handleRequestCuration = () => {
      //TODO: Acutally implement something
      console.log("Curation requested");
    }

  if (!isOpen) return null;

  return (
    <>
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
        <div className="w-full max-w-4xl max-h-[90vh] flex flex-col rounded-lg bg-white shadow-lg">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
            <h2 className="text-lg font-semibold text-gray-800">{t("annotationReview.title")}</h2>
            <button
              onClick={onClose}
              className="rounded-md p-2 text-gray-400 hover:text-gray-500"
            >
              <XMarkIcon className="h-6 w-6" />
            </button>
          </div>

          {/* Content */}
          <div className="flex-1 overflow-y-auto px-6 py-4 space-y-6">
            {/* Loading State */}
            {loading && (
              <div className="flex justify-center py-8">
                <p className="text-gray-500">{t("annotationReview.loading")}</p>
              </div>
            )}

            {/* Error State */}
            {error && (
              <div className="bg-red-50 border border-red-200 rounded-md p-4">
                <p className="text-sm text-red-700">{error}</p>
              </div>
            )}

            {/* Header Entities */}
            {!loading && !error && (
              <>
                
                {/* Warning if no entities were generated */}
                {headerEntities.length === 0 && Object.keys(subentryEntities).length === 0 && (
                  <div className="bg-yellow-50 border border-yellow-200 rounded-md p-4 mb-4">
                    <p className="text-sm text-yellow-800">
                      <strong>{t("annotationReview.noEntitiesTitle")}</strong>{" "}
                      {t("annotationReview.noEntitiesBody")}
                    </p>
                  </div>
                )}
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <h3 className="text-base font-semibold text-gray-900">{t("annotationReview.headerEntities")}</h3>
                    
                    <button
                      onClick={() => addEntity("header")}
                      className="inline-flex items-center gap-1 px-3 py-1.5 border border-green-300 text-sm font-medium rounded-md text-green-700 bg-green-50 hover:bg-green-100"
                    >
                      <PlusIcon className="h-4 w-4" />
                      {t("annotationReview.addEntity")}
                    </button>
                  </div>

                  {/* Original Header Text */}
                  {headerText && (
                    <div className="mb-4 p-4 bg-gray-50 border border-gray-200 rounded-md">
                      <p className="text-sm text-gray-800 leading-relaxed">{headerText}</p>
                    </div>
                  )}

                  {headerEntities.length === 0 ? (
                    <p className="text-sm text-gray-500 py-4">{t("annotationReview.noHeaderEntities")}</p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="min-w-full divide-y divide-gray-300 border border-gray-300">
                        <thead className="bg-gray-50">
                          <tr>
                            <th className="px-4 py-3 text-left text-sm font-semibold text-gray-900 w-1/3">
                              {t("annotationReview.type")}
                            </th>
                            <th className="px-4 py-3 text-left text-sm font-semibold text-gray-900 flex-1">
                              {t("annotationReview.value")}
                            </th>
                            <th className="px-4 py-3 text-left text-sm font-semibold text-gray-900 w-20">
                              {t("annotationReview.action")}
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-200">
                          {headerEntities.map((entity, idx) => {
                            const entityId = entity.id;
                            const isEditing = editingId === entityId;

                            return (
                              <tr key={idx} className={isEditing ? "bg-blue-50" : ""}>
                                <td className="px-4 py-3 text-sm">
                                  {isEditing ? (
                                    <input
                                      type="text"
                                      value={editingType}
                                      onChange={(e) => setEditingType(e.target.value)}
                                      className="block w-full rounded-md border-gray-300 py-1.5 px-2 text-sm focus:border-blue-500 focus:ring-blue-500"
                                    />
                                  ) : (
                                    <span className="text-gray-900 font-medium">{entity.type}</span>
                                  )}
                                </td>
                                <td className="px-4 py-3 text-sm">
                                  {isEditing ? (
                                    <input
                                      type="text"
                                      value={editingValue}
                                      onChange={(e) => setEditingValue(e.target.value)}
                                      className="block w-full rounded-md border-gray-300 py-1.5 px-2 text-sm focus:border-blue-500 focus:ring-blue-500"
                                    />
                                  ) : (
                                    <span className="text-gray-700">{entity.value}</span>
                                  )}
                                </td>
                                <td className="px-4 py-3 text-sm">
                                  <div className="flex items-center gap-2">
                                    {isEditing ? (
                                      <>
                                        <button
                                          onClick={() => saveEdit("header")}
                                          className="text-blue-600 hover:text-blue-700 font-medium text-xs"
                                        >
                                          {t("annotationReview.save")}
                                        </button>
                                        <button
                                          onClick={cancelEdit}
                                          className="text-gray-500 hover:text-gray-700 font-medium text-xs"
                                        >
                                          {t("common.cancel")}
                                        </button>
                                      </>
                                    ) : (
                                      <>
                                        <button
                                          onClick={() => startEdit(entity)}
                                          className="text-gray-400 hover:text-gray-600"
                                          title={t("annotationReview.edit")}
                                        >
                                          <PencilIcon className="h-4 w-4" />
                                        </button>
                                        <button
                                          onClick={() => deleteEntity("header", undefined, entityId)}
                                          className="text-gray-400 hover:text-red-600"
                                          title={t("annotationReview.delete")}
                                        >
                                          <TrashIcon className="h-4 w-4" />
                                        </button>
                                      </>
                                    )}
                                  </div>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                {/* Subentry Entities */}
                {Object.keys(subentryEntities).length > 0 && (
                  <div>
                    <h3 className="text-base font-semibold text-gray-900 mb-3">{t("annotationReview.subentryEntities")}</h3>
                    <div className="space-y-4">
                      {Object.entries(subentryEntities).map(([subentryKey, entities]) => (
                        <div key={subentryKey} className="border border-gray-200 rounded-lg p-4">
                          <div className="flex items-center justify-between mb-3">
                            <h4 className="text-sm font-semibold text-gray-700">
                              {t("annotationReview.subentry", { key: subentryKey })}
                            </h4>
                            <button
                              onClick={() => addEntity("subentry", subentryKey)}
                              className="inline-flex items-center gap-1 px-2 py-1 border border-green-300 text-xs font-medium rounded text-green-700 bg-green-50 hover:bg-green-100"
                            >
                              <PlusIcon className="h-3 w-3" />
                              {t("annotationReview.add")}
                            </button>
                          </div>
                          {/* Original Subentry Text */}
                          {subentryTexts?.[subentryKey] && (
                            <div className="mb-4 p-3 bg-gray-50 border border-gray-200 rounded-md">
                              <p className="text-sm text-gray-800 leading-relaxed">{subentryTexts[subentryKey]}</p>
                            </div>
                          )}

                          {entities.length === 0 ? (
                            <p className="text-xs text-gray-500">{t("annotationReview.noEntities")}</p>
                          ) : (
                            <div className="overflow-x-auto">
                              <table className="min-w-full divide-y divide-gray-300 border border-gray-300">
                                <thead className="bg-gray-50">
                                  <tr>
                                    <th className="px-3 py-2 text-left text-xs font-semibold text-gray-900 w-1/3">
                                      {t("annotationReview.type")}
                                    </th>
                                    <th className="px-3 py-2 text-left text-xs font-semibold text-gray-900 flex-1">
                                      {t("annotationReview.value")}
                                    </th>
                                    <th className="px-3 py-2 text-left text-xs font-semibold text-gray-900 w-16">
                                      {t("annotationReview.action")}
                                    </th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-gray-200">
                                  {entities.map((entity, idx) => {
                                    const entityId = entity.id;
                                    const isEditing = editingId === entityId;

                                    return (
                                      <tr key={idx} className={isEditing ? "bg-blue-50" : ""}>
                                        <td className="px-3 py-2 text-xs">
                                          {isEditing ? (
                                            <input
                                              type="text"
                                              value={editingType}
                                              onChange={(e) => setEditingType(e.target.value)}
                                              className="block w-full rounded border-gray-300 py-1 px-1.5 text-xs focus:border-blue-500 focus:ring-blue-500"
                                            />
                                          ) : (
                                            <span className="text-gray-900 font-medium">{entity.type}</span>
                                          )}
                                        </td>
                                        <td className="px-3 py-2 text-xs">
                                          {isEditing ? (
                                            <input
                                              type="text"
                                              value={editingValue}
                                              onChange={(e) => setEditingValue(e.target.value)}
                                              className="block w-full rounded border-gray-300 py-1 px-1.5 text-xs focus:border-blue-500 focus:ring-blue-500"
                                            />
                                          ) : (
                                            <span className="text-gray-700">{entity.value}</span>
                                          )}
                                        </td>
                                        <td className="px-3 py-2 text-xs">
                                          <div className="flex items-center gap-1">
                                            {isEditing ? (
                                              <>
                                                <button
                                                  onClick={() => saveEdit("subentry", subentryKey)}
                                                  className="text-blue-600 hover:text-blue-700 font-medium text-xs"
                                                >
                                                  {t("annotationReview.save")}
                                                </button>
                                              </>
                                            ) : (
                                              <>
                                                <button
                                                  onClick={() => startEdit(entity)}
                                                  className="text-gray-400 hover:text-gray-600"
                                                  title={t("annotationReview.edit")}
                                                >
                                                  <PencilIcon className="h-3 w-3" />
                                                </button>
                                                <button
                                                  onClick={() =>
                                                    deleteEntity("subentry", subentryKey, entityId)
                                                  }
                                                  className="text-gray-400 hover:text-red-600"
                                                  title={t("annotationReview.delete")}
                                                >
                                                  <TrashIcon className="h-3 w-3" />
                                                </button>
                                              </>
                                            )}
                                          </div>
                                        </td>
                                      </tr>
                                    );
                                  })}
                                </tbody>
                              </table>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}

            {/* Submit Result Message */}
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
                  {submitResult.success ? t("annotationReview.success") : t("annotationReview.error")}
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

          {/* Footer with Action Buttons */}
          <div className="flex justify-between items-center border-t border-gray-200 px-6 py-4 bg-gray-50">
            <div className="flex items-center space-x-4">
              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="curated-checkbox"
                  checked={isCurated}
                  onChange={(e) => setIsCurated(e.target.checked)}
                  className="h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                />
                <label htmlFor="curated-checkbox" className="ml-2 text-sm text-gray-700">
                  {t("annotationReview.curated")}
                </label>
              </div>
              {!submitResult && (
                <button
                  onClick={handleRequestCuration}
                  disabled={submitting || isCurated}
                  className={`rounded-md px-4 py-2 text-sm font-medium ${
                    submitting || isCurated
                      ? "bg-gray-300 text-gray-500 cursor-not-allowed"
                      : "border border-gray-300 text-gray-700 bg-white hover:bg-gray-50"
                  }`}
                >
                  {t("annotationReview.requestCuration")}
                </button>
              )}
            </div>

            {!submitResult && (
              <div className="flex space-x-2">
                <button
                  onClick={handleReject}
                  disabled={submitting || loading}
                  className={`rounded-md px-4 py-2 text-sm font-medium ${
                    submitting || loading
                      ? "bg-gray-300 text-gray-500 cursor-not-allowed"
                      : "border border-gray-300 text-gray-700 bg-white hover:bg-gray-50"
                  }`}
                >
                  {submitting ? t("annotationReview.processing") : t("annotationReview.reject")}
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
                  {t("annotationReview.retry")}
                </button>
                <button
                  onClick={handleAccept}
                  disabled={submitting || loading}
                  className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
                    submitting || loading
                      ? "bg-gray-400 cursor-not-allowed"
                      : "bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
                  }`}
                >
                  {submitting ? t("annotationReview.processing") : t("annotationReview.accept")}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
      {/* Confirm Dialog for Reject */}
      <ConfirmDialog
        isOpen={confirmDialogOpen}
        title={t("annotationReview.confirmRejectTitle")}
        message={t("annotationReview.confirmRejectMessage")}
        confirmText={t("annotationReview.reject")}
        cancelText={t("common.cancel")}
        isDangerous={true}
        onConfirm={handleConfirmReject}
        onCancel={() => setConfirmDialogOpen(false)}
        isLoading={submitting}
      />
    </>
  );
};

export default AnnotationReviewDialog;
