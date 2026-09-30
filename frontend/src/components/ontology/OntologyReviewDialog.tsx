import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { apiUrl } from "../../config/api";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import {
  OntologyGeneratedData,
  ontologyVersionIdentity,
} from "../../types/ontologyContracts";
import {
  OntologyMergeConflict,
  OntologyMergeDecisionState,
  OntologyMergePrepareResponse,
  OntologyMergeReviewData,
} from "../../types/ontologyMergeReview";
import {
  DownloadFormat,
  downloadFile,
  formatBodyForDownload,
  formatDownloadFilename,
} from "../../utils/download";
import {
  calculateNextVersion,
  formatVersionWithoutPrefix,
} from "../../utils/versionUtils";
import ConfirmDialog from "../ConfirmDialog";
import VersionBumpDialog from "../VersionBump";
import AnnotationLabelEditorDialog, {
  OntologyLabelFileContent,
} from "./AnnotationLabelEditorDialog";
import DownloadMenu from "../ui/DownloadMenu";
import ModalShell from "../ui/ModalShell";
import OntologyReviewPanel from "./review/OntologyReviewPanel";
import {
  areAllDecisionsComplete,
  buildDecisionPayloads,
  buildInitialDecisionMap,
  isDecisionComplete,
} from "./review/ontologyMergeDecisionState";

interface OntologyReviewDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  version: string;
  targetOntologyVersion?: string;
  annotationVersion?: string;
  generatedData?: OntologyGeneratedData | null;
  onRetry?: () => void;
  onApplied?: (result: OntologyMergePrepareResponse) => void | Promise<void>;
}

type SectionKey = "prompts" | "explanation" | "tbox" | "abox";
const MOCK_GITHUB_ONTOLOGY_UPLOAD = false;


const OntologyReviewDialog: React.FC<OntologyReviewDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  version,
  targetOntologyVersion,
  annotationVersion,
  generatedData,
  onRetry,
  onApplied,
}) => {
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const { t } = useTranslation();
  const effectiveTargetVersion = targetOntologyVersion || version;
  // generated tbox/abox, explanation, soruce + target entities with similarity-scores, 
  // same/different fields, structured rdf triples and ttl 
  const [reviewData, setReviewData] = useState<OntologyMergeReviewData | null>(null);
  // add/merge/reject, selected target iri, for merges also field-level decisions (add/replace/reject)
  const [decisions, setDecisions] = useState<
    Record<string, OntologyMergeDecisionState>
  >({});
  const [expandedSections, setExpandedSections] = useState<Record<SectionKey, boolean>>({
    prompts: false,
    explanation: true,
    tbox: true,
    abox: false,
  });
  const [editingTbox, setEditingTbox] = useState(false);
  const [tboxDraft, setTboxDraft] = useState("");
  const [tboxEditError, setTboxEditError] = useState<string | null>(null);
  const [savingTbox, setSavingTbox] = useState(false);
  const [editingAbox, setEditingAbox] = useState(false);
  const [aboxDraft, setAboxDraft] = useState("");
  const [aboxEditError, setAboxEditError] = useState<string | null>(null);
  const [savingAbox, setSavingAbox] = useState(false);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [reviewLoadError, setReviewLoadError] = useState<string | null>(null);
  const [submitResult, setSubmitResult] = useState<{
    success: boolean;
    message: string;
  } | null>(null);
  const [conflicts, setConflicts] = useState<OntologyMergeConflict[]>([]);
  const [confirmDialogOpen, setConfirmDialogOpen] = useState(false);
  const [labelEditorOpen, setLabelEditorOpen] = useState(false);
  const [versionBumpDialogOpen, setVersionBumpDialogOpen] = useState(false);
  const [annotationLabels, setAnnotationLabels] = useState<string[] | null>(null);
  const [pendingPublishResult, setPendingPublishResult] =
    useState<OntologyMergePrepareResponse | null>(null);
  const mergedOntologyFiles = useMemo(
    () =>
      Object.entries(pendingPublishResult?.merged_ontology_files || {})
        .filter(([, ttlContent]) => ttlContent.trim())
        .map(([id, ttlContent]) => ({ id, ttl_content: ttlContent })),
    [pendingPublishResult]
  );
  const labelFiles = useMemo<OntologyLabelFileContent[]>(
    () => mergedOntologyFiles,
    [mergedOntologyFiles]
  );
  const mergePublishedRef = useRef(false);

  const downloadBaseName = useMemo(
    () => `ontology_${regestId || "unknown"}_${version || "latest"}`,
    [regestId, version]
  );

  const fetchMergeReviewData = useCallback(async () => {
    if (!regestId || !version || !effectiveTargetVersion) {
      throw new Error(t("ontologyReview.errors.loadFailed"));
    }
    const response = await fetchJSON<{
      success?: boolean;
      data?: OntologyMergeReviewData;
      message?: string;
      error?: string;
    }>(apiUrl("/api/ontology/merge-review"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        regest_id: regestId,
        version,
        branch: activeBranch,
        target_ontology_version: effectiveTargetVersion,
      }),
    });
    if (!response.success || !response.data) {
      throw new Error(
        response.error || response.message || t("ontologyReview.errors.loadFailed")
      );
    }
    return response.data;
  }, [activeBranch, effectiveTargetVersion, fetchJSON, regestId, t, version]);

  const loadMergeReview = useCallback(async () => {
    try {
      setLoading(true);
      setReviewLoadError(null);
      setSubmitResult(null);
      setConflicts([]);
      setLabelEditorOpen(false);
      setVersionBumpDialogOpen(false);
      setAnnotationLabels(null);
      setPendingPublishResult(null);
      const data = await fetchMergeReviewData();
      setReviewData(data);
      setDecisions(buildInitialDecisionMap(data.rows, data.target_documents));
      setEditingTbox(false);
      setTboxDraft("");
      setTboxEditError(null);
      setEditingAbox(false);
      setAboxDraft("");
      setAboxEditError(null);
    } catch (error) {
      setReviewData(null);
      setDecisions({});
      setReviewLoadError(
        error instanceof Error ? error.message : t("ontologyReview.errors.loadFailed")
      );
    } finally {
      setLoading(false);
    }
  }, [fetchMergeReviewData, t]);

  useEffect(() => {
    if (isOpen) {
      mergePublishedRef.current = false;
      void loadMergeReview();
    }
  }, [isOpen, loadMergeReview]);

  const allDecisionsComplete = reviewData
    ? areAllDecisionsComplete(reviewData.rows, decisions)
    : false;
  const unresolvedCount = reviewData
    ? reviewData.rows.filter(
        (row) => !isDecisionComplete(decisions[row.source.iri])
      ).length
    : 0;

  const handleStartTboxEdit = () => {
    if (!reviewData) {
      return;
    }
    setExpandedSections((previous) => ({ ...previous, tbox: true }));
    setTboxDraft(reviewData.tbox);
    setTboxEditError(null);
    setEditingTbox(true);
  };

  const handleCancelTboxEdit = () => {
    setTboxDraft("");
    setTboxEditError(null);
    setEditingTbox(false);
  };

  const handleSaveTbox = async () => {
    if (!reviewData || !tboxDraft.trim()) {
      return;
    }

    try {
      setSavingTbox(true);
      setTboxEditError(null);
      const updateResponse = await fetchJSON<{
        success?: boolean;
        message?: string;
        error?: string;
      }>(apiUrl("/api/ontology/merge-review/tbox"), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          regest_id: regestId,
          version,
          branch: activeBranch,
          tbox: tboxDraft,
        }),
      });
      if (!updateResponse.success) {
        throw new Error(
          updateResponse.error ||
            updateResponse.message ||
            t("ontologyReview.merge.tboxSaveFailed")
        );
      }

      try {
        const refreshedReview = await fetchMergeReviewData();
        setReviewData(refreshedReview);
        setDecisions(
          buildInitialDecisionMap(
            refreshedReview.rows,
            refreshedReview.target_documents
          )
        );
        setConflicts([]);
        setSubmitResult(null);
        setPendingPublishResult(null);
        setAnnotationLabels(null);
        setLabelEditorOpen(false);
        setVersionBumpDialogOpen(false);
        setReviewLoadError(null);
        setTboxDraft("");
        setEditingTbox(false);
      } catch (error) {
        setTboxEditError(
          t("ontologyReview.merge.tboxSavedRefreshFailed", {
            error:
              error instanceof Error
                ? error.message
                : t("ontologyReview.errors.loadFailed"),
          })
        );
      }
    } catch (error) {
      setTboxEditError(
        error instanceof Error
          ? error.message
          : t("ontologyReview.merge.tboxSaveFailed")
      );
    } finally {
      setSavingTbox(false);
    }
  };

  const handleStartAboxEdit = () => {
    if (!reviewData) {
      return;
    }
    setExpandedSections((previous) => ({ ...previous, abox: true }));
    setAboxDraft(reviewData.abox);
    setAboxEditError(null);
    setEditingAbox(true);
  };

  const handleCancelAboxEdit = () => {
    setAboxDraft("");
    setAboxEditError(null);
    setEditingAbox(false);
  };

  const handleSaveAbox = async () => {
    if (!reviewData || !aboxDraft.trim()) {
      return;
    }

    try {
      setSavingAbox(true);
      setAboxEditError(null);
      const updateResponse = await fetchJSON<{
        success?: boolean;
        message?: string;
        error?: string;
      }>(apiUrl("/api/ontology/merge-review/abox"), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          regest_id: regestId,
          version,
          branch: activeBranch,
          abox: aboxDraft,
        }),
      });
      if (!updateResponse.success) {
        throw new Error(
          updateResponse.error ||
            updateResponse.message ||
            t("ontologyReview.merge.aboxSaveFailed")
        );
      }

      setReviewData((previous) =>
        previous ? { ...previous, abox: aboxDraft } : previous
      );
      setSubmitResult(null);
      setPendingPublishResult(null);
      setAnnotationLabels(null);
      setLabelEditorOpen(false);
      setVersionBumpDialogOpen(false);
      setAboxDraft("");
      setEditingAbox(false);
    } catch (error) {
      setAboxEditError(
        error instanceof Error
          ? error.message
          : t("ontologyReview.merge.aboxSaveFailed")
      );
    } finally {
      setSavingAbox(false);
    }
  };

  const handlePrepareMerge = async () => {
    if (pendingPublishResult) {
      if (annotationLabels) {
        setVersionBumpDialogOpen(true);
      } else {
        setLabelEditorOpen(true);
      }
      return;
    }
    if (
      !reviewData ||
      !allDecisionsComplete ||
      editingTbox ||
      savingTbox ||
      editingAbox ||
      savingAbox
    ) {
      return;
    }
    try {
      setSubmitting(true);
      setSubmitResult(null);
      const response = await fetchJSON<OntologyMergePrepareResponse>(
        apiUrl("/api/ontology/merge-prepare"),
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            regest_id: regestId,
            version,
            branch: activeBranch,
            target_ontology_version: effectiveTargetVersion,
            decisions: buildDecisionPayloads(reviewData.rows, decisions),
          }),
        }
      );
      if (!response.success) {
        throw new Error(
          response.error ||
            response.message ||
            t("ontologyReview.merge.applyFailed")
        );
      }
      if (response.status === "conflicts") {
        setConflicts(response.conflicts || []);
        return;
      }
      if (response.status !== "applied") {
        throw new Error(t("ontologyReview.merge.applyFailed"));
      }
      setConflicts([]);
      setPendingPublishResult(response);
      setAnnotationLabels(null);
      setLabelEditorOpen(true);
    } catch (error) {
      setSubmitResult({
        success: false,
        message:
          error instanceof Error
            ? error.message
            : t("ontologyReview.merge.applyFailed"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handlePublishMergedOntology = async (
    versionType: "major" | "minor" | "patch",
    commitMessage: string
  ): Promise<boolean> => {
    if (!pendingPublishResult) {
      throw new Error(t("ontologyReview.merge.publishMissingMergedOntology"));
    }
    if (!annotationLabels?.length) {
      throw new Error(t("annotationLabelEditor.emptySelection"));
    }
    const fallbackMergedTtl = pendingPublishResult.merged_ontology_ttl?.trim();
    if (!mergedOntologyFiles.length && !fallbackMergedTtl) {
      throw new Error(t("ontologyReview.merge.publishMissingMergedOntology"));
    }
    if (
      !pendingPublishResult.edited_snippet_tbox?.trim() ||
      !pendingPublishResult.edited_snippet_abox?.trim()
    ) {
      throw new Error(t("ontologyReview.merge.publishFailed"));
    }

    const nextVersion = formatVersionWithoutPrefix(
      calculateNextVersion(effectiveTargetVersion || "0.0.0", versionType)
    );
    let publishResultPatch: Partial<OntologyMergePrepareResponse> = {
      version: nextVersion,
      snippet_persisted: true,
      abox_persisted: true,
    };

    if (MOCK_GITHUB_ONTOLOGY_UPLOAD) {
      console.info("Mocked ontology GitHub upload", {
        version: nextVersion,
        versionType,
        commitMessage,
        mergedOntologyPath: pendingPublishResult.merged_ontology_path,
      });
    } else {
      const response = await fetchJSON<{
        success?: boolean;
        ontology_id?: string;
        version?: string;
        error?: string;
        message?: string;
      }>(apiUrl("/api/ontology/merge-publish"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          regest_id: regestId,
          version,
          branch: activeBranch,
          ontology_files: mergedOntologyFiles,
          ttl_content: fallbackMergedTtl,
          ontology_identity: ontologyVersionIdentity(activeBranch, nextVersion),
          annotation_labels: annotationLabels,
          changelog_entry: commitMessage,
          commit_prefix: `[${versionType.toUpperCase()}] `,
          annotation_version: annotationVersion || null,
          tbox: pendingPublishResult.edited_snippet_tbox,
          abox: pendingPublishResult.edited_snippet_abox,
        }),
      });

      if (!response.success) {
        throw new Error(
          response.error ||
            response.message ||
            t("ontologyReview.merge.publishFailed")
        );
      }
      publishResultPatch = {
        ...publishResultPatch,
        ontology_id: response.ontology_id,
        version: response.version || nextVersion,
      };
      setPendingPublishResult((previous) =>
        previous
          ? {
              ...previous,
              ...publishResultPatch,
            }
          : previous
      );
    }

    mergePublishedRef.current = true;
    setLabelEditorOpen(false);
    setVersionBumpDialogOpen(false);
    onClose();
    try {
      await onApplied?.({
        ...pendingPublishResult,
        ...publishResultPatch,
      });
    } catch (refreshError) {
      console.warn("Ontology data refresh after merge publish failed:", refreshError);
    }
    return true;
  };

  const rejectCurrentOntology = useCallback(
    () =>
      fetchJSON<{ success?: boolean; message?: string; error?: string }>(
        apiUrl("/api/ontology/reject"),
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ regest_id: regestId, version, branch: activeBranch }),
        }
      ),
    [activeBranch, fetchJSON, regestId, version]
  );

  const handleConfirmReject = async () => {
    try {
      setSubmitting(true);
      setConfirmDialogOpen(false);
      const response = await rejectCurrentOntology();
      if (!response.success) {
        throw new Error(response.error || t("ontologyReview.reject.failed"));
      }
      onClose();
    } catch (error) {
      setSubmitResult({
        success: false,
        message:
          error instanceof Error ? error.message : t("ontologyReview.reject.failed"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetry = async () => {
    try {
      setSubmitting(true);
      const response = await rejectCurrentOntology();
      if (!response.success) {
        throw new Error(response.error || t("ontologyReview.retry.deleteFailed"));
      }
      onRetry?.();
      onClose();
    } catch (error) {
      setSubmitResult({
        success: false,
        message:
          error instanceof Error ? error.message : t("ontologyReview.retry.failed"),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleCloseWithCleanup = async () => {
    if (mergePublishedRef.current) {
      onClose();
      return;
    }
    try {
      await rejectCurrentOntology();
    } catch {
      // Best-effort cleanup on cancel.
    }
    onClose();
  };

  const formatDownloadContent = useCallback(
    (format: DownloadFormat): string => {
      const payload = {
        regest_id: regestId,
        ontology_version: version,
        target_ontology_version: effectiveTargetVersion,
        annotation_version: annotationVersion,
        explanation: reviewData?.explanation || generatedData?.explanation || "",
        tbox: reviewData?.tbox || generatedData?.tbox || "",
        abox: reviewData?.abox || generatedData?.abox || "",
      };
      if (format === "json") {
        return formatBodyForDownload(payload, format);
      }
      const heading = format === "md" ? "#" : "";
      const subheading = format === "md" ? "##" : "";
      const codeStart = format === "md" ? "```ttl" : "";
      const codeEnd = format === "md" ? "```" : "";
      return [
        `${heading} Ontology Export`.trim(),
        `Regest ID: ${payload.regest_id}`,
        `Generated version: ${payload.ontology_version}`,
        `Target ontology version: ${payload.target_ontology_version}`,
        payload.annotation_version
          ? `Annotation version: ${payload.annotation_version}`
          : null,
        "",
        `${subheading} Explanation`.trim(),
        payload.explanation,
        "",
        `${subheading} TBox`.trim(),
        codeStart,
        payload.tbox,
        codeEnd,
        "",
        `${subheading} ABox`.trim(),
        codeStart,
        payload.abox,
        codeEnd,
      ]
        .filter((line): line is string => line !== null)
        .join("\n");
    },
    [
      annotationVersion,
      effectiveTargetVersion,
      generatedData,
      regestId,
      reviewData,
      version,
    ]
  );

  if (!isOpen) {
    return null;
  }

  return (
    <>
      <ModalShell
        title={t("ontologyReview.title")}
        onClose={() => void handleCloseWithCleanup()}
        closeDisabled={submitting || savingTbox || savingAbox}
        headerActions={
          <DownloadMenu
            label={t("common.download", { defaultValue: "Download" })}
            iconOnly={true}
            disabled={!reviewData || editingTbox || editingAbox}
            busy={submitting || savingTbox || savingAbox}
            defaultFilename={downloadBaseName}
            onSelectFormat={(format) =>
              downloadFile({
                filename: formatDownloadFilename(downloadBaseName, format),
                content: formatDownloadContent(format),
                format,
              })
            }
          />
        }
        size="screen"
        containerClassName="flex h-[92vh] flex-col"
        bodyClassName="flex min-h-0 flex-1 flex-col p-0"
      >
        <OntologyReviewPanel
          t={t}
          data={reviewData}
          reviewLoadError={reviewLoadError}
          loading={loading}
          submitting={submitting}
          editingTbox={editingTbox}
          savingTbox={savingTbox}
          tboxDraft={tboxDraft}
          tboxEditError={tboxEditError}
          editingAbox={editingAbox}
          savingAbox={savingAbox}
          aboxDraft={aboxDraft}
          aboxEditError={aboxEditError}
          submitResult={submitResult}
          conflicts={conflicts}
          expandedSections={expandedSections}
          decisions={decisions}
          targetDocuments={reviewData?.target_documents || []}
          allDecisionsComplete={allDecisionsComplete}
          unresolvedCount={unresolvedCount}
          onToggleSection={(section) =>
            setExpandedSections((previous) => ({
              ...previous,
              [section]: !previous[section],
            }))
          }
          onDecisionChange={(sourceIri, decision) => {
            setDecisions((previous) => ({ ...previous, [sourceIri]: decision }));
            setSubmitResult(null);
            setPendingPublishResult(null);
            setAnnotationLabels(null);
            setLabelEditorOpen(false);
            setVersionBumpDialogOpen(false);
          }}
          onStartTboxEdit={handleStartTboxEdit}
          onTboxDraftChange={(value) => {
            setTboxDraft(value);
            setTboxEditError(null);
          }}
          onCancelTboxEdit={handleCancelTboxEdit}
          onSaveTbox={() => void handleSaveTbox()}
          onStartAboxEdit={handleStartAboxEdit}
          onAboxDraftChange={(value) => {
            setAboxDraft(value);
            setAboxEditError(null);
          }}
          onCancelAboxEdit={handleCancelAboxEdit}
          onSaveAbox={() => void handleSaveAbox()}
          onCloseWithCleanup={() => void handleCloseWithCleanup()}
          onOpenRejectConfirm={() => setConfirmDialogOpen(true)}
          onRetry={() => void handleRetry()}
          onPrepareMerge={() => void handlePrepareMerge()}
        />
      </ModalShell>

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

      <VersionBumpDialog
        isOpen={versionBumpDialogOpen}
        onClose={() => {
          setVersionBumpDialogOpen(false);
          setLabelEditorOpen(true);
        }}
        onSubmit={handlePublishMergedOntology}
        currentVersion={effectiveTargetVersion || "0.0.0"}
      />

      <AnnotationLabelEditorDialog
        isOpen={labelEditorOpen}
        branch={activeBranch}
        ontologyFiles={labelFiles}
        initialSelection={annotationLabels}
        onClose={() => setLabelEditorOpen(false)}
        onSubmit={(labels) => {
          setAnnotationLabels(labels);
          setLabelEditorOpen(false);
          setVersionBumpDialogOpen(true);
        }}
      />
    </>
  );
};

export default OntologyReviewDialog;
