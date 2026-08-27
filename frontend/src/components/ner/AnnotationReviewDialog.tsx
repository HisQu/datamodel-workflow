import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "../../auth/AuthContext";
import ConfirmDialog from "../ConfirmDialog";
import { useTranslation } from "react-i18next";
import { apiUrl } from "../../config/api";
import AnnotationTextEditor, { EditableAnnotationEntity } from "./AnnotationTextEditor";
import AppButton from "../ui/AppButton";
import LoadingIndicator from "../ui/LoadingIndicator";
import ModalShell from "../ui/ModalShell";
import StatusMessage from "../ui/StatusMessage";
import DownloadMenu from "../ui/DownloadMenu";
import { DownloadFormat, downloadFile, formatDownloadFilename, formatBodyForDownload } from "../../utils/download";
import { inferAnnotationSpans, SpannedAnnotationEntity } from "../../utils/annotationSpans";

interface Entity extends EditableAnnotationEntity {}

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
  header_entities: Array<{ type: string; value: string; start?: number; end?: number }>;
  subentry_entities: Array<{
    subentry_index: number;
    type: string;
    value: string;
    start?: number;
    end?: number;
  }>;
}

function serializeEntityForApi(entity: Entity): { type: string; value: string; start?: number; end?: number } {
  const serialized: { type: string; value: string; start?: number; end?: number } = {
    type: entity.type,
    value: entity.value,
  };
  if (typeof entity.start === "number" && typeof entity.end === "number") {
    serialized.start = entity.start;
    serialized.end = entity.end;
  }
  return serialized;
}

function formatEntitySpan(
  entity: { start?: number; end?: number },
  spanLabel: string
): string {
  if (typeof entity.start !== "number" || typeof entity.end !== "number") {
    return "";
  }
  return ` [${spanLabel}: ${entity.start}-${entity.end}]`;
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

  const [headerEntities, setHeaderEntities] = useState<Array<SpannedAnnotationEntity<Entity>>>([]);
  const [subentryEntities, setSubentryEntities] = useState<
    Record<string, Array<SpannedAnnotationEntity<SubentryEntity>>>
  >({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitResult, setSubmitResult] = useState<{ success: boolean; message: string } | null>(null);
  const [selectedAnnotationId, setSelectedAnnotationId] = useState<string | null>(null);
  const [isCurated, setIsCurated] = useState(false);
  const [confirmDialogOpen, setConfirmDialogOpen] = useState(false);
  const [generationPlaceholder, setGenerationPlaceholder] = useState(false);
  const [omittedEntityCount, setOmittedEntityCount] = useState(0);

  const subentryEntries = useMemo(() => Object.entries(subentryEntities), [subentryEntities]);
  const subentryTextKeys = Object.keys(subentryTexts || {});
  const subentryEntityKeys = subentryEntries.map(([key]) => key);
  const subentryKeys = Array.from(new Set([...subentryTextKeys, ...subentryEntityKeys])).sort(
    (left, right) => Number.parseInt(left, 10) - Number.parseInt(right, 10)
  );
  const subentryEntityCount = subentryEntries.reduce((sum, [, entities]) => sum + entities.length, 0);
  const showNoEntitiesWarning = headerEntities.length === 0 && subentryEntityCount === 0;
  const flattenedSubentryEntities = useMemo(
    () =>
      subentryEntries.flatMap(([key, entities]) =>
        entities.map((entity) => ({
          ...serializeEntityForApi(entity),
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
      setSelectedAnnotationId(null);
      setOmittedEntityCount(0);
      const response = await fetchJSON<{
        success?: boolean;
        data?: {
          header_entities?: Array<{ type: string; value: string; id?: string; start?: number; end?: number }>;
          subentry_entities?: Array<{
            type: string;
            value: string;
            id?: string;
            subentry_index?: number;
            start?: number;
            end?: number;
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

      const headerCandidates: Entity[] = (response.data.header_entities || []).map(
        (entity, index) => ({
          type: entity.type,
          value: entity.value,
          start: entity.start,
          end: entity.end,
          id: entity.id || `header-${index}`,
        })
      );
      // this works even if the returned annotations have no start and end indices. if we want to expand the prompt to also provide those, we can remove the manual inference
      const inferredHeader = inferAnnotationSpans(headerText || "", headerCandidates);
      setHeaderEntities(inferredHeader.spanned);

      const nextSubentries: Record<string, SubentryEntity[]> = {};
      let nextOmittedCount = inferredHeader.omitted.length;
      (response.data.subentry_entities || []).forEach((entity, index) => {
        const oneBasedSubentryIndex = (entity.subentry_index || 0) + 1;
        const subentryKey = String(oneBasedSubentryIndex);
        if (!nextSubentries[subentryKey]) {
          nextSubentries[subentryKey] = [];
        }
        nextSubentries[subentryKey].push({
          type: entity.type,
          value: entity.value,
          start: entity.start,
          end: entity.end,
          subentry_index: entity.subentry_index,
          id: entity.id || `subentry-${subentryKey}-${index}`,
        });
      });
      const inferredSubentries: Record<string, Array<SpannedAnnotationEntity<SubentryEntity>>> = {};
      Object.entries(nextSubentries).forEach(([subentryKey, entities]) => {
        const inferred = inferAnnotationSpans(subentryTexts?.[subentryKey] || "", entities);
        inferredSubentries[subentryKey] = inferred.spanned;
        nextOmittedCount += inferred.omitted.length;
      });
      setSubentryEntities(inferredSubentries);
      setOmittedEntityCount(nextOmittedCount);
    } catch (requestError) {
      setError(
        requestError instanceof Error ? requestError.message : t("annotationReview.errors.unknown")
      );
    } finally {
      setLoading(false);
    }
  }, [branch, fetchJSON, guideline_version, headerText, regestId, subentryTexts, t]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    void fetchAnnotations();
  }, [fetchAnnotations, isOpen]);

  const addHeaderAnnotation = (annotation: Omit<SpannedAnnotationEntity<Entity>, "id">) => {
    const newEntity: SpannedAnnotationEntity<Entity> = {
      ...annotation,
      id: createTempEntityId(),
    };
    setHeaderEntities((previous) => [...previous, newEntity]);
    setSelectedAnnotationId(newEntity.id);
  };

  const addSubentryAnnotation = (
    subentryKey: string,
    annotation: Omit<SpannedAnnotationEntity<Entity>, "id">
  ) => {
    const newEntity: SpannedAnnotationEntity<SubentryEntity> = {
      ...annotation,
      id: createTempEntityId(),
      subentry_index: Math.max(Number.parseInt(subentryKey, 10) - 1, 0),
    };
    setSubentryEntities((previous) => ({
      ...previous,
      [subentryKey]: [...(previous[subentryKey] || []), newEntity],
    }));
    setSelectedAnnotationId(newEntity.id);
  };

  const updateAnnotationType = (entityId: string, type: string) => {
    setHeaderEntities((previous) =>
      previous.map((entity) => (entity.id === entityId ? { ...entity, type } : entity))
    );
    setSubentryEntities((previous) =>
      Object.fromEntries(
        Object.entries(previous).map(([subentryKey, entities]) => [
          subentryKey,
          entities.map((entity) => (entity.id === entityId ? { ...entity, type } : entity)),
        ])
      )
    );
  };

  const deleteAnnotation = (entityId: string) => {
    setHeaderEntities((previous) => previous.filter((entity) => entity.id !== entityId));
    setSubentryEntities((previous) =>
      Object.fromEntries(
        Object.entries(previous).map(([subentryKey, entities]) => [
          subentryKey,
          entities.filter((entity) => entity.id !== entityId),
        ])
      )
    );
    setSelectedAnnotationId((previous) => (previous === entityId ? null : previous));
  };

  const buildDownloadPayload = useCallback((): AnnotationDownloadPayload => {
    const headerForExport = headerEntities.map(serializeEntityForApi);
    const subentryForExport = flattenedSubentryEntities;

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
        `${index + 1}. ${entity.type}: ${entity.value}${formatEntitySpan(
          entity,
          t("annotationReview.export.span")
        )}`
      );
      const subentryLines = payload.subentry_entities.map((entity, index) =>
        `${index + 1}. ${entity.type}: ${entity.value}${formatEntitySpan(
          entity,
          t("annotationReview.export.span")
        )}`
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
            header_entities: headerEntities.map(serializeEntityForApi),
            subentry_entities: flattenedSubentryEntities,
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

  const handleClose = async () => {
    if (!generationPlaceholder) {
      onClose();
      return;
    }

    try {
      setSubmitting(true);
      setSubmitResult(null);
      const response = await rejectReview();
      if (response.success) {
        onClose();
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
        onClose={() => {
          void handleClose();
        }}
        closeDisabled={submitting || loading}
        headerActions={
          <DownloadMenu
            label={t("common.download", { defaultValue: "Download" })}
            iconOnly={true}
            disabled={loading}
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
                  disabled={submitting || loading}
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

        {!loading ? (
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

            {omittedEntityCount > 0 ? (
              <StatusMessage tone="warning" className="mb-4">
                {t("annotationReview.omittedEntities", { count: omittedEntityCount })}
              </StatusMessage>
            ) : null}

            <p className="app-text-muted text-sm">
              {t("annotationReview.selectionHintRest")}
            </p>

            <AnnotationTextEditor
              title={t("annotationReview.headerEntities")}
              text={headerText || ""}
              entities={headerEntities}
              editable={true}
              selectedId={selectedAnnotationId}
              emptyText={t("annotationReview.emptyText")}
              selectLabel={t("annotationReview.selectLabel")}
              addLabel={t("annotationReview.addEntity")}
              deleteLabel={t("annotationReview.delete")}
              onAddAnnotation={addHeaderAnnotation}
              onUpdateAnnotationType={updateAnnotationType}
              onDeleteAnnotation={deleteAnnotation}
              onSelectAnnotation={setSelectedAnnotationId}
            />

            {subentryKeys.length > 0 ? (
              <section>
                <h3 className="app-title mb-3 text-base font-semibold">
                  {t("annotationReview.subentryEntities")}
                </h3>
                <div className="space-y-4">
                  {subentryKeys.map((subentryKey) => (
                    <AnnotationTextEditor
                      key={subentryKey}
                      title={t("annotationReview.subentry", { key: subentryKey })}
                      text={subentryTexts?.[subentryKey] || ""}
                      entities={subentryEntities[subentryKey] || []}
                      editable={true}
                      selectedId={selectedAnnotationId}
                      emptyText={t("annotationReview.emptyText")}
                      selectLabel={t("annotationReview.selectLabel")}
                      addLabel={t("annotationReview.addEntity")}
                      deleteLabel={t("annotationReview.delete")}
                      onAddAnnotation={(annotation) => addSubentryAnnotation(subentryKey, annotation)}
                      onUpdateAnnotationType={updateAnnotationType}
                      onDeleteAnnotation={deleteAnnotation}
                      onSelectAnnotation={setSelectedAnnotationId}
                    />
                  ))}
                </div>
              </section>
            ) : null}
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
