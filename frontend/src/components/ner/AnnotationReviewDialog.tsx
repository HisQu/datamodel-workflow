import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "../../auth/AuthContext";
import ConfirmDialog from "../ConfirmDialog";
import { useTranslation } from "react-i18next";
import { apiUrl } from "../../config/api";
import { EntityRow } from "../ui/EntityTable";
import AnnotationEntityEditorSection from "./AnnotationEntityEditorSection";
import AppButton from "../ui/AppButton";
import LoadingIndicator from "../ui/LoadingIndicator";
import ModalShell from "../ui/ModalShell";
import StatusMessage from "../ui/StatusMessage";
import DownloadMenu from "../ui/DownloadMenu";
import { DownloadFormat, downloadFile, formatDownloadFilename, formatBodyForDownload } from "../../utils/download";

interface Entity extends EntityRow {
  id: string;
}

interface SubentryEntity extends Entity {
  subentry_index?: number;
}

interface AnnotationReviewDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  guideline_version: string;
  branch: string;
  onRetry?: () => void;
  onSuccess?: () => void;
  headerText?: string;
  subentryTexts?: Record<string, string>;
}

function createTempEntityId(): string { return `temp-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`; }

interface AnnotationDownloadPayload {
  regest_id: string;
  guideline_version: string;
  header_text?: string;
  subentry_texts?: Record<string, string>;
  header_entities: Array<{ type: string; value: string }>;
  subentry_entities: Array<{ subentry_index: number; type: string; value: string }>;
}

const AnnotationReviewDialog: React.FC<AnnotationReviewDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  guideline_version,
  branch,
  onRetry,
  onSuccess,
  headerText,
  subentryTexts,
}) => {
  const { fetchJSON } = useAuth();
  const { t } = useTranslation();

  const [headerEntities, setHeaderEntities] = useState<Entity[]>([]);
  const [subentryEntities, setSubentryEntities] = useState<Record<string, SubentryEntity[]>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState<{ success: boolean; message: string } | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingType, setEditingType] = useState("");
  const [editingValue, setEditingValue] = useState("");
  const [isCurated, setIsCurated] = useState(false);
  const [confirmDialogOpen, setConfirmDialogOpen] = useState(false);
  const [generationPlaceholder, setGenerationPlaceholder] = useState(false);

  const subentryEntries = useMemo(() => Object.entries(subentryEntities), [subentryEntities]);
  const showNoEntitiesWarning = headerEntities.length === 0 && subentryEntries.length === 0;
  const flattenedSubentryEntities = useMemo(
    () =>
      subentryEntries.flatMap(([key, entities]) =>
        entities.map(({ type, value }) => ({
          type,
          value,
          subentry_index: Math.max(Number.parseInt(key, 10) - 1, 0),
        }))
      ),
    [subentryEntries]
  );
  const downloadBaseName = useMemo(
    () => `annotations_${regestId || "unknown"}_${guideline_version || "latest"}`,
    [guideline_version, regestId]
  );

  const fetchAnnotations = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      setGenerationPlaceholder(false);
      const response = await fetchJSON<{
        success?: boolean;
        data?: {
          header_entities?: Array<{ type: string; value: string; id?: string }>;
          subentry_entities?: Array<{
            type: string;
            value: string;
            id?: string;
            subentry_index?: number;
          }>;
          generation_placeholder?: boolean;
        };
        error?: string;
      }>(apiUrl("/api/ner/review"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          regest_id: regestId,
          version: guideline_version,
          branch,
        }),
      });

      if (!response.success || !response.data) {
        setError(response.error || t("annotationReview.errors.fetchFailed"));
        return;
      }

      setGenerationPlaceholder(Boolean(response.data.generation_placeholder));

      const nextHeaderEntities: Entity[] = (response.data.header_entities || []).map(
        (entity, index) => ({
          type: entity.type,
          value: entity.value,
          id: entity.id || `header-${index}`,
        })
      );
      setHeaderEntities(nextHeaderEntities);

      const nextSubentries: Record<string, SubentryEntity[]> = {};
      (response.data.subentry_entities || []).forEach((entity, index) => {
        const oneBasedSubentryIndex = (entity.subentry_index || 0) + 1;
        const subentryKey = String(oneBasedSubentryIndex);
        if (!nextSubentries[subentryKey]) {
          nextSubentries[subentryKey] = [];
        }
        nextSubentries[subentryKey].push({
          type: entity.type,
          value: entity.value,
          subentry_index: entity.subentry_index,
          id: entity.id || `subentry-${subentryKey}-${index}`,
        });
      });
      setSubentryEntities(nextSubentries);
    } catch (requestError) {
      setError(
        requestError instanceof Error ? requestError.message : t("annotationReview.errors.unknown")
      );
    } finally {
      setLoading(false);
    }
  }, [branch, fetchJSON, guideline_version, regestId, t]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    void fetchAnnotations();
  }, [fetchAnnotations, isOpen]);

  const startEdit = (entity: EntityRow) => {
    setEditingId(entity.id || null);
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
      window.alert(t("annotationReview.errors.typeValueRequired"));
      return;
    }

    if (section === "header") {
      setHeaderEntities((previous) =>
        previous.map((entity) =>
          entity.id === editingId ? { ...entity, type: editingType, value: editingValue } : entity
        )
      );
    } else if (subentryKey) {
      setSubentryEntities((previous) => ({
        ...previous,
        [subentryKey]: (previous[subentryKey] || []).map((entity) =>
          entity.id === editingId ? { ...entity, type: editingType, value: editingValue } : entity
        ),
      }));
    }

    cancelEdit();
  };

  const deleteEntity = (section: "header" | "subentry", subentryKey?: string, entityId?: string) => {
    if (!entityId) {
      return;
    }
    if (section === "header") {
      setHeaderEntities((previous) => previous.filter((entity) => entity.id !== entityId));
      return;
    }
    if (!subentryKey) {
      return;
    }
    setSubentryEntities((previous) => ({
      ...previous,
      [subentryKey]: (previous[subentryKey] || []).filter((entity) => entity.id !== entityId),
    }));
  };

  const addEntity = (section: "header" | "subentry", subentryKey?: string) => {
    const newEntity: Entity = {
      type: t("annotationReview.defaultEntityType"),
      value: t("annotationReview.defaultEntityValue"),
      id: createTempEntityId(),
    };

    if (section === "header") {
      setHeaderEntities((previous) => [...previous, newEntity]);
      startEdit(newEntity);
      return;
    }

    if (!subentryKey) {
      return;
    }

    const subentryEntity: SubentryEntity = {
      ...newEntity,
      subentry_index: Math.max(Number.parseInt(subentryKey, 10) - 1, 0),
    };
    setSubentryEntities((previous) => ({
      ...previous,
      [subentryKey]: [...(previous[subentryKey] || []), subentryEntity],
    }));
    startEdit(subentryEntity);
  };

  const buildDownloadPayload = useCallback((): AnnotationDownloadPayload => {
    const headerForExport = headerEntities.map(({ type, value }) => ({ type, value }));
    const subentryForExport = flattenedSubentryEntities.map(({ subentry_index, type, value }) => ({
      subentry_index,
      type,
      value,
    }));

    return {
      regest_id: regestId,
      guideline_version,
      header_text: headerText,
      subentry_texts: subentryTexts,
      header_entities: headerForExport,
      subentry_entities: subentryForExport,
    };
  }, [flattenedSubentryEntities, guideline_version, headerEntities, headerText, regestId, subentryTexts]);

  const formatDownloadContent = useCallback(
    (format: DownloadFormat): string => {
      const payload = buildDownloadPayload();
      if (format === "json") {
        return formatBodyForDownload(payload, format);
      }

      const headerLines = payload.header_entities.map((entity, index) =>
        `${index + 1}. ${entity.type}: ${entity.value}`
      );
      const subentryLines = payload.subentry_entities.map((entity, index) =>
        `${index + 1}. ${entity.type}: ${entity.value}`
      );

      if (format === "md") {
        return [
          `# ${t("annotationReview.export.title")}`,
          `- ${t("annotationReview.export.regestId")}: ${payload.regest_id}`,
          `- ${t("annotationReview.export.guidelineVersion")}: ${payload.guideline_version}`,
          "",
          `## ${t("annotationReview.export.headerEntities")}`,
          ...(headerLines.length > 0
            ? headerLines
            : [`_${t("annotationReview.export.noHeaderEntities")}_`]),
          "",
          `## ${t("annotationReview.export.subentryEntities")}`,
          ...(subentryLines.length > 0
            ? subentryLines
            : [`_${t("annotationReview.export.noSubentryEntities")}_`]),
        ].join("\n");
      }

      return [
        t("annotationReview.export.title"),
        `${t("annotationReview.export.regestId")}: ${payload.regest_id}`,
        `${t("annotationReview.export.guidelineVersion")}: ${payload.guideline_version}`,
        "",
        t("annotationReview.export.headerEntities"),
        ...(headerLines.length > 0
          ? headerLines
          : [`- ${t("annotationReview.export.noHeaderEntities")}`]),
        "",
        t("annotationReview.export.subentryEntities"),
        ...(subentryLines.length > 0
          ? subentryLines
          : [`- ${t("annotationReview.export.noSubentryEntities")}`]),
      ].join("\n");
    },
    [buildDownloadPayload, t]
  );

  const handleDownload = useCallback(
    (format: DownloadFormat) => {
      downloadFile({
        filename: formatDownloadFilename(downloadBaseName, format),
        content: formatDownloadContent(format),
        format,
      });
    },
    [downloadBaseName, formatDownloadContent]
  );

  const handleAccept = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);
      const response = await fetchJSON<{ success?: boolean; message?: string; error?: string }>(
        apiUrl("/api/ner/accept"),
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            regest_id: regestId,
            version: guideline_version,
            branch,
            header_entities: headerEntities.map(({ type, value }) => ({ type, value })),
            subentry_entities: flattenedSubentryEntities.map(({ type, value, subentry_index }) => ({
              type,
              value,
              subentry_index,
            })),
          }),
        }
      );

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
        return;
      }

      setSubmitResult({
        success: false,
        message: response.error || t("annotationReview.accept.failed"),
      });
    } catch (requestError) {
      setSubmitResult({
        success: false,
        message: requestError instanceof Error ? requestError.message : t("annotationReview.errors.unknown"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const rejectReview = async () => {
    const response = await fetchJSON<{ success?: boolean; error?: string }>(apiUrl("/api/ner/reject"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ regest_id: regestId, version: guideline_version, branch }),
    });
    return response;
  };

  const handleConfirmReject = async () => {
    try {
      setSubmitting(true);
      setSubmitResult(null);
      setConfirmDialogOpen(false);
      const response = await rejectReview();
      if (response.success) {
        if (onSuccess) {
          onSuccess();
        } else {
          onClose();
        }
        return;
      }

      setSubmitResult({
        success: false,
        message: response.error || t("annotationReview.reject.failed"),
      });
    } catch (requestError) {
      setSubmitResult({
        success: false,
        message: requestError instanceof Error ? requestError.message : t("annotationReview.errors.unknown"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = async () => {
    try {
      setSubmitting(true);
      const response = await rejectReview();
      if (response.success) {
        onRetry?.();
        onClose();
      } else {
        setSubmitResult({ success: false, message: t("annotationReview.retry.deleteFailed") });
      }
    } catch (requestError) {
      setSubmitResult({
        success: false,
        message: requestError instanceof Error ? requestError.message : t("annotationReview.retry.failed"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  if (!isOpen) {
    return null;
  }

  return (
    <>
      <ModalShell
        title={t("annotationReview.title")}
        onClose={onClose}
        closeDisabled={submitting}
        headerActions={
          <DownloadMenu
            label={t("common.download", { defaultValue: "Download" })}
            iconOnly={true}
            disabled={loading || !!error}
            busy={submitting}
            defaultFilename={downloadBaseName}
            onSelectFormat={handleDownload}
          />
        }
        size="4xl"
        bodyClassName="max-h-[calc(90vh-138px)] space-y-6 overflow-y-auto px-6 py-4"
        footer={
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <label className="flex items-center">
                <input
                  type="checkbox"
                  id="curated-checkbox"
                  checked={isCurated}
                  onChange={(event) => setIsCurated(event.target.checked)}
                  className="app-checkbox"
                />
                <span className="app-text-muted ml-2 text-sm">{t("annotationReview.curated")}</span>
              </label>
              {!submitResult ? (
                <AppButton type="button" disabled={submitting || isCurated} variant="secondary">
                  {t("annotationReview.requestCuration")}
                </AppButton>
              ) : null}
            </div>
            {!submitResult ? (
              <div className="flex items-center gap-2">
                <AppButton
                  type="button"
                  onClick={() => setConfirmDialogOpen(true)}
                  disabled={submitting || loading}
                  variant="danger"
                >
                  {submitting ? t("annotationReview.processing") : t("annotationReview.actions.reject")}
                </AppButton>
                <AppButton
                  type="button"
                  onClick={handleRetry}
                  disabled={submitting}
                  variant="secondary"
                >
                  {t("annotationReview.actions.retry")}
                </AppButton>
                <AppButton
                  type="button"
                  onClick={handleAccept}
                  disabled={submitting || loading || generationPlaceholder}
                  variant="primary"
                >
                  {submitting ? t("annotationReview.processing") : t("annotationReview.actions.accept")}
                </AppButton>
              </div>
            ) : null}
          </div>
        }
      >
        {loading ? (
          <LoadingIndicator label={t("annotationReview.loading")} className="py-8" />
        ) : null}

        {error ? (
          <StatusMessage tone="error">{error}</StatusMessage>
        ) : null}

        {!loading && !error ? (
          <>
            {generationPlaceholder ? (
              <StatusMessage tone="warning" title={t("generationPlaceholder.title")} className="mb-4">
                {t("generationPlaceholder.detailHint")}
              </StatusMessage>
            ) : null}

            {showNoEntitiesWarning ? (
              <StatusMessage tone="warning" title={t("annotationReview.noEntitiesTitle")} className="mb-4">
                {t("annotationReview.noEntitiesBody")}
              </StatusMessage>
            ) : null}

            <AnnotationEntityEditorSection
              headerEntities={headerEntities}
              subentryEntries={subentryEntries}
              headerText={headerText}
              subentryTexts={subentryTexts}
              editingId={editingId}
              editingType={editingType}
              editingValue={editingValue}
              onEditingTypeChange={setEditingType}
              onEditingValueChange={setEditingValue}
              onAddHeaderEntity={() => addEntity("header")}
              onAddSubentryEntity={(subentryKey) => addEntity("subentry", subentryKey)}
              onSaveHeaderEdit={() => saveEdit("header")}
              onSaveSubentryEdit={(subentryKey) => saveEdit("subentry", subentryKey)}
              onCancelEdit={cancelEdit}
              onEditEntity={startEdit}
              onDeleteHeaderEntity={(entityId) => deleteEntity("header", undefined, entityId)}
              onDeleteSubentryEntity={(subentryKey, entityId) =>
                deleteEntity("subentry", subentryKey, entityId)
              }
              t={t}
            />
          </>
        ) : null}

        {submitResult ? (
          <StatusMessage
            tone={submitResult.success ? "success" : "error"}
            title={submitResult.success ? t("annotationReview.success") : t("annotationReview.error")}
          >
            {submitResult.message}
          </StatusMessage>
        ) : null}
      </ModalShell>

      <ConfirmDialog
        isOpen={confirmDialogOpen}
        title={t("annotationReview.confirmRejectTitle")}
        message={t("annotationReview.confirmRejectMessage")}
        confirmText={t("annotationReview.actions.reject")}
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
