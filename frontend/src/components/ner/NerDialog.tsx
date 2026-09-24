import React, { useMemo, useState, useEffect, useRef } from "react";
import { useAuth } from "../../auth/AuthContext";
import AnnotationReviewDialog from "./AnnotationReviewDialog";
import { WorkflowDialogState } from "../../types/workflowTypes";
import { useTranslation } from "react-i18next";
import { createApiClient } from "../../api/client";
import { useModelCatalog } from "../../hooks/useModelCatalog";
import { normalizeTagVersion, useGithubTags } from "../../hooks/useGithubTags";
import { useWorkflowRunner } from "../../hooks/useWorkflowRunner";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import AppButton from "../ui/AppButton";
import ModalShell from "../ui/ModalShell";
import NerGenerationForm from "./NerGenerationForm";
import { normalizeRegestIdInput } from "../../utils/regestIdFormatter";

type NerCreationMode = "generate" | "copy";

interface CopySourceOption {
  version: string;
  created_at?: string | null;
  header_entity_count: number;
  subentry_entity_count: number;
}

interface ExistingAnnotationVersion {
  version: string;
  generation_placeholder?: boolean;
}

interface NERGenerationDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  currentGuidelineVersion?: string;
  headerText?: string;
  subentryTexts?: Record<string, string>;
  onDataUpdate?: (context?: {
    source: "annotation-accept";
    regestId: string;
    version: string;
  }) => Promise<void>;
  workflowState?: Extract<WorkflowDialogState, "ner-generate" | "ner-review">;
  reviewVersionFromUrl?: string;
  onWorkflowStateChange?: (
    nextState: Extract<WorkflowDialogState, "none" | "ner-generate" | "ner-review">,
    payload?: { reviewVersion?: string }
  ) => void;
}

const NERGenerationDialog: React.FC<NERGenerationDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  currentGuidelineVersion,
  headerText,
  subentryTexts,
  onDataUpdate,
  workflowState = "ner-generate",
  reviewVersionFromUrl = "",
  onWorkflowStateChange,
}) => {
  const { fetchJSON, accessToken } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const { t } = useTranslation();
  const api = createApiClient(fetchJSON);
  const { runWorkflowWithEvents } = useWorkflowRunner();

  const {
    models: modelOptions,
    selectedModel,
    selectedEntry,
    setSelectedModel,
    loading: modelsLoading,
    error: modelsError,
    unavailableProviders: unavailableModelProviders,
    reload: reloadModels,
  } = useModelCatalog({
    api,
    useCase: "ner",
    noModelsError: t("ner.errors.noModels"),
    loadFailedError: t("ner.errors.modelsLoadFailed"),
  });

  const {
    tags,
    loading: tagsLoading,
    reload: reloadTags,
  } = useGithubTags({
    api,
    kind: "annotation",
    branch: activeBranch,
  });

  const [selectedGuidelineVersion, setSelectedGuidelineVersion] = useState("");
  const [minVersion, setMinVersion] = useState("");
  const [isMinVersionDirty, setIsMinVersionDirty] = useState(false);
  const [topN, setTopN] = useState(5);
  const [exampleLimit, setExampleLimit] = useState(10);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isCopying, setIsCopying] = useState(false);
  const [result, setResult] = useState<{ success: boolean; message: string } | null>(null);
  const [creationMode, setCreationMode] = useState<NerCreationMode>("generate");
  const [copySources, setCopySources] = useState<CopySourceOption[]>([]);
  const [selectedCopySourceVersion, setSelectedCopySourceVersion] = useState("");
  const [copySourcesLoading, setCopySourcesLoading] = useState(false);
  const [copySourcesError, setCopySourcesError] = useState<string | null>(null);
  const [existingAnnotationVersions, setExistingAnnotationVersions] = useState<ExistingAnnotationVersion[]>([]);
  const [existingAnnotationVersionsLoading, setExistingAnnotationVersionsLoading] = useState(false);
  const [existingAnnotationVersionsError, setExistingAnnotationVersionsError] = useState<string | null>(null);

  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [generatedVersion, setGeneratedVersion] = useState<string>("");
  const [reviewGuidelineVersion, setReviewGuidelineVersion] = useState("");
  const isWorkflowStateControlled = typeof onWorkflowStateChange === "function";

  const [progress, setProgress] = useState(0);
  const [progressStep, setProgressStep] = useState("");
  const wasOpenRef = useRef(false);
  const copySourcesRequestRef = useRef(0);
  const existingAnnotationVersionsRequestRef = useRef(0);

  // guard against direct queries like 1/12 from the searchinput
  const normalizedRegestId = normalizeRegestIdInput(regestId);
  const effectiveRegestId = normalizedRegestId || regestId;
  // map v1.12 to 1.12 for comparison with existing annotation versions TODO: refactor to have a consistent version format across the app so we don't have to normalize here
  const existingAnnotationVersionSet = useMemo(
    () =>
      new Set(
        existingAnnotationVersions.map((annotation) =>
          normalizeTagVersion(annotation.version)
        )
      ),
    [existingAnnotationVersions]
  );

  // = GitHub annotation guideline tags minus mongodb annotation versions for the current regest 
    const availableTags = useMemo(
    () =>
      tags.filter(
        (tag) => !existingAnnotationVersionSet.has(normalizeTagVersion(tag.name))
      ),
    [existingAnnotationVersionSet, tags]
  );

  useEffect(() => {
    if (availableTags.length > 0) {
      if (selectedGuidelineVersion && availableTags.some((tag) => tag.name === selectedGuidelineVersion)) {
        return;
      }
      if (currentGuidelineVersion) {
        const matchingTag = availableTags.find((tag) => tag.name === `v${currentGuidelineVersion}`);
        setSelectedGuidelineVersion(matchingTag ? matchingTag.name : availableTags[0].name);
      } else {
        setSelectedGuidelineVersion(availableTags[0].name);
      }
    } else if (!tagsLoading && !existingAnnotationVersionsLoading) {
      setSelectedGuidelineVersion("");
    }
  }, [
    availableTags,
    currentGuidelineVersion,
    existingAnnotationVersionsLoading,
    selectedGuidelineVersion,
    tagsLoading,
  ]);

  useEffect(() => {
    setSelectedGuidelineVersion("");
    setIsMinVersionDirty(false);
    setMinVersion("");
    setExistingAnnotationVersions([]);
    setExistingAnnotationVersionsError(null);
  }, [activeBranch]);

  useEffect(() => {
    if (!isOpen) {
      wasOpenRef.current = false;
      return;
    }

    if (wasOpenRef.current) {
      return;
    }

    wasOpenRef.current = true;
    void reloadTags();
    void reloadModels();
  }, [isOpen, reloadModels, reloadTags]);

  useEffect(() => {
    if (!isOpen || !effectiveRegestId) {
      existingAnnotationVersionsRequestRef.current += 1;
      setExistingAnnotationVersions([]);
      setExistingAnnotationVersionsError(null);
      setExistingAnnotationVersionsLoading(false);
      return;
    }

    const requestId = existingAnnotationVersionsRequestRef.current + 1;
    existingAnnotationVersionsRequestRef.current = requestId;

    const loadExistingAnnotationVersions = async () => {
      try {
        setExistingAnnotationVersionsLoading(true);
        setExistingAnnotationVersionsError(null);
        const response = await api.get<{
          success?: boolean;
          data?: { versions?: ExistingAnnotationVersion[] };
          error?: string;
          message?: string;
        }>(
          `/api/ner/versions/${encodeURIComponent(effectiveRegestId)}?branch=${encodeURIComponent(
            activeBranch
          )}`
        );

        if (existingAnnotationVersionsRequestRef.current !== requestId) {
          return;
        }

        if (!response.success) {
          setExistingAnnotationVersions([]);
          setExistingAnnotationVersionsError(
            response.error || response.message || t("ner.errors.annotationVersionsLoadFailed")
          );
          return;
        }

        setExistingAnnotationVersions(response.data?.versions || []);
      } catch (err) {
        if (existingAnnotationVersionsRequestRef.current !== requestId) {
          return;
        }
        setExistingAnnotationVersions([]);
        setExistingAnnotationVersionsError(
          err instanceof Error ? err.message : t("ner.errors.annotationVersionsLoadFailed")
        );
      } finally {
        if (existingAnnotationVersionsRequestRef.current === requestId) {
          setExistingAnnotationVersionsLoading(false);
        }
      }
    };

    void loadExistingAnnotationVersions();
  }, [activeBranch, api, effectiveRegestId, isOpen, t]);

  useEffect(() => {
    if (selectedGuidelineVersion && !isMinVersionDirty) {
      const versionNumber = selectedGuidelineVersion.startsWith('v')
        ? selectedGuidelineVersion.substring(1)
        : selectedGuidelineVersion;
      setMinVersion(versionNumber);
    } else if (!selectedGuidelineVersion && !isMinVersionDirty) {
      setMinVersion("");
    }
  }, [selectedGuidelineVersion, isMinVersionDirty]);

  useEffect(() => {
    if (!isOpen) {
      setReviewDialogOpen(false);
      setGeneratedVersion("");
      setReviewGuidelineVersion("");
      setResult(null);
      setProgress(0);
      setProgressStep("");
      setIsGenerating(false);
      setIsCopying(false);
      setCreationMode("generate");
      setCopySources([]);
      setSelectedCopySourceVersion("");
      setCopySourcesError(null);
      setCopySourcesLoading(false);
      setExistingAnnotationVersions([]);
      setExistingAnnotationVersionsError(null);
      setExistingAnnotationVersionsLoading(false);
      return;
    }

    if (workflowState === "ner-review") {
      if (reviewVersionFromUrl) {
        setGeneratedVersion(reviewVersionFromUrl);
      }
      setReviewDialogOpen(true);
    } else if (workflowState === "ner-generate") {
      setReviewDialogOpen(false);
    }
  }, [isOpen, workflowState, reviewVersionFromUrl]);

  useEffect(() => {
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setReviewGuidelineVersion("");
    setResult(null);
    setProgress(0);
    setProgressStep("");
    setIsGenerating(false);
    setIsCopying(false);
    setCreationMode("generate");
    setCopySources([]);
    setSelectedCopySourceVersion("");
    setCopySourcesError(null);
    setCopySourcesLoading(false);
    setExistingAnnotationVersions([]);
    setExistingAnnotationVersionsError(null);
    setExistingAnnotationVersionsLoading(false);
  }, [regestId]);

  const shouldShowReviewDialog =
    reviewDialogOpen &&
    (!isWorkflowStateControlled || workflowState === "ner-review");
  const matchingReviewTag = tags.find(
    (tag) => normalizeTagVersion(tag.name) === normalizeTagVersion(reviewVersionFromUrl)
  );
  const labelGuidelineSource = reviewGuidelineVersion
    ? "selected"
    : reviewVersionFromUrl
      ? matchingReviewTag
        ? "annotation-version"
        : currentGuidelineVersion
          ? "document-current"
          : "unknown"
      : "unknown";
  const labelGuidelineVersion = reviewGuidelineVersion || (
    reviewVersionFromUrl
      ? matchingReviewTag
        ? normalizeTagVersion(matchingReviewTag.name)
        : normalizeTagVersion(currentGuidelineVersion || "")
      : ""
  );

  useEffect(() => {
    if (
      !isOpen ||
      creationMode !== "copy" ||
      !selectedGuidelineVersion ||
      !effectiveRegestId
    ) {
      setCopySources([]);
      setSelectedCopySourceVersion("");
      setCopySourcesError(null);
      setCopySourcesLoading(false);
      return;
    }

    const requestId = copySourcesRequestRef.current + 1;
    copySourcesRequestRef.current = requestId;

    const loadCopySources = async () => {
      try {
        setCopySourcesLoading(true);
        setCopySourcesError(null);
        const targetVersion = normalizeTagVersion(selectedGuidelineVersion);
        const response = await api.get<{
          success?: boolean;
          data?: { versions?: CopySourceOption[] };
          error?: string;
          message?: string;
        }>(
          `/api/ner/copy-sources/${encodeURIComponent(effectiveRegestId)}?branch=${encodeURIComponent(
            activeBranch
          )}&target_version=${encodeURIComponent(targetVersion)}`
        );

        if (copySourcesRequestRef.current !== requestId) {
          return;
        }

        if (!response.success) {
          setCopySources([]);
          setSelectedCopySourceVersion("");
          setCopySourcesError(
            response.error || response.message || t("ner.errors.copySourcesLoadFailed")
          );
          return;
        }

        const nextSources = response.data?.versions || [];
        setCopySources(nextSources);
        setSelectedCopySourceVersion((previous) =>
          nextSources.some((source) => source.version === previous)
            ? previous
            : nextSources[0]?.version || ""
        );
      } catch (err) {
        if (copySourcesRequestRef.current !== requestId) {
          return;
        }
        setCopySources([]);
        setSelectedCopySourceVersion("");
        setCopySourcesError(
          err instanceof Error ? err.message : t("ner.errors.copySourcesLoadFailed")
        );
      } finally {
        if (copySourcesRequestRef.current === requestId) {
          setCopySourcesLoading(false);
        }
      }
    };

    void loadCopySources();
  }, [
    activeBranch,
    api,
    creationMode,
    effectiveRegestId,
    isOpen,
    selectedGuidelineVersion,
    t,
  ]);

  const handleGenerate = async () => {
    if (!selectedEntry) {
      setResult({
        success: false,
        message: t("ner.errors.modelRequired"),
      });
      return;
    }

    try {
      setIsGenerating(true);
      setResult(null);
      setProgress(0);
      setProgressStep(t("ner.progress.starting"));

      const versionNumber = normalizeTagVersion(selectedGuidelineVersion);
      setReviewGuidelineVersion(versionNumber);

      const requestBody = {
        model: selectedEntry.provider_model_id,
        provider: selectedEntry.provider,
        guideline_version: versionNumber,
        regest_ids: [effectiveRegestId],
        branch: activeBranch,
        min_version: minVersion || undefined,
        top_n: topN,
        example_limit: exampleLimit
      };

      const response = await api.post<{
        success?: boolean;
        message?: string;
        session_id?: string;
      }>("/api/ner/generate", requestBody);

      if (response.success && response.session_id) {
        const tryRecoverCompletedReview = async (): Promise<boolean> => {
          try {
            const reviewResponse = await api.post<{
              success?: boolean;
              data?: {
                has_entities?: boolean;
                header_entities?: unknown[];
                subentry_entities?: unknown[];
              };
            }>(
              "/api/ner/review",
              {
                regest_id: effectiveRegestId,
                version: versionNumber,
                branch: activeBranch,
              }
            );

            const hasGeneratedEntities =
              reviewResponse?.data?.has_entities === true ||
              (reviewResponse?.data?.header_entities?.length || 0) > 0 ||
              (reviewResponse?.data?.subentry_entities?.length || 0) > 0;

            if (reviewResponse?.success && hasGeneratedEntities) {
              setResult({
                success: true,
                message: t("ner.progress.completedOpenReview"),
              });
              setGeneratedVersion(versionNumber);
              setReviewDialogOpen(true);
              onWorkflowStateChange?.("ner-review", { reviewVersion: versionNumber });
              return true;
            }
          } catch (recoveryError) {
            console.warn("NER review recovery probe failed:", recoveryError);
          }
          return false;
        };

        let pipelineResult: any;
        try {
          pipelineResult = await runWorkflowWithEvents({
            kind: "ner",
            sessionId: response.session_id,
            accessToken,
            fetchJSON,
            fetchProgress: () => api.get<any>(`/api/ner/progress/${response.session_id}`),
            waitLiveStepLabel: t("ner.progress.waitLive"),
            processingStepLabel: t("ner.progress.processing"),
            onProgress: (step, percent0to100) => {
              setProgress(percent0to100);
              setProgressStep(step);
            },
            maxUnchangedRetries: 480,
          });
        } catch (pollError) {
          const pollMessage =
            pollError instanceof Error ? pollError.message.toLowerCase() : "";
          const isTimeoutError =
            pollMessage.includes("timed out") || pollMessage.includes("timeout");
          const shouldAttemptRecovery =
            !isTimeoutError &&
            (pollMessage.includes("stalled") ||
              pollMessage.includes("session lost") ||
              pollMessage.includes("expired") ||
              pollMessage.includes("completed but no result"));

          if (shouldAttemptRecovery && (await tryRecoverCompletedReview())) {
            return;
          }
          throw pollError;
        }
        
        if (pipelineResult.success) {
          setResult({
            success: true,
            message: pipelineResult.message || t("ner.success.generationDone"),
          });
          setGeneratedVersion(versionNumber);
          setReviewDialogOpen(true);
          onWorkflowStateChange?.("ner-review", { reviewVersion: versionNumber });
        } else if (pipelineResult.review_available) {
          setResult({
            success: false,
            message: pipelineResult.message || t("ner.errors.pipelineFailed"),
          });
          const reviewVersion = pipelineResult.review_version || versionNumber;
          setGeneratedVersion(reviewVersion);
          setReviewDialogOpen(true);
          onWorkflowStateChange?.("ner-review", { reviewVersion });
        } else {
          setResult({
            success: false,
            message: pipelineResult.message || t("ner.errors.pipelineFailed"),
          });
        }
        
      } else {
        setResult({
          success: false,
          message: response.message || t("ner.errors.startFailed"),
        });
      }

    } catch (err) {
      console.error("Error generating annotations:", err);
      setResult({
        success: false,
        message: err instanceof Error ? err.message : t("ner.errors.generationFailed"),
      });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleCopyDraft = async () => {
    if (!selectedCopySourceVersion) {
      setResult({
        success: false,
        message: t("ner.errors.sourceVersionRequired"),
      });
      return;
    }

    try {
      setIsCopying(true);
      setResult(null);

      const versionNumber = normalizeTagVersion(selectedGuidelineVersion);
      setReviewGuidelineVersion(versionNumber);
      const response = await api.post<{
        success?: boolean;
        message?: string;
        data?: { version?: string };
        error?: string;
      }>("/api/ner/copy-draft", {
        regest_id: effectiveRegestId,
        source_version: selectedCopySourceVersion,
        target_version: versionNumber,
        branch: activeBranch,
      });

      if (response.success) {
        const reviewVersion = response.data?.version || versionNumber;
        setResult({
          success: true,
          message: response.message || t("ner.success.copyDraftReady"),
        });
        setGeneratedVersion(reviewVersion);
        setReviewDialogOpen(true);
        onWorkflowStateChange?.("ner-review", { reviewVersion });
        return;
      }

      setResult({
        success: false,
        message:
          response.error || response.message || t("ner.errors.copyDraftFailed"),
      });
    } catch (err) {
      setResult({
        success: false,
        message: err instanceof Error ? err.message : t("ner.errors.copyDraftFailed"),
      });
    } finally {
      setIsCopying(false);
    }
  };

  const handleReviewDialogClose = () => {
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setReviewGuidelineVersion("");
    setResult(null);
    onWorkflowStateChange?.("ner-generate");
  };

  const handleReviewDialogRetry = () => {
    setResult(null);
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setReviewGuidelineVersion("");
    setIsGenerating(false);
    onWorkflowStateChange?.("ner-generate");
  };

  const handleReviewDialogSuccess = async (action: "accept" | "reject") => {
    const acceptedVersion = generatedVersion || reviewVersionFromUrl;
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setReviewGuidelineVersion("");
    setResult(null);
    onWorkflowStateChange?.("none");
    onClose();

    if (!onDataUpdate) {
      return;
    }

    if (action === "accept" && acceptedVersion) {
      await onDataUpdate({
        source: "annotation-accept",
        regestId: effectiveRegestId,
        version: acceptedVersion,
      });
      return;
    }

    if (action === "reject") {
      await onDataUpdate();
    }
  };

  const handleClose = () => {
    setResult(null);
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setReviewGuidelineVersion("");
    setIsMinVersionDirty(false);
    setIsCopying(false);
    setCreationMode("generate");
    setCopySources([]);
    setSelectedCopySourceVersion("");
    setCopySourcesError(null);
    setCopySourcesLoading(false);
    if (selectedGuidelineVersion) {
      const versionNumber = normalizeTagVersion(selectedGuidelineVersion);
      setMinVersion(versionNumber);
    } else {
      setMinVersion("");
    }
    onWorkflowStateChange?.("none");
    onClose();
  };

  if (!isOpen) return null;

  const isBusy = isGenerating || isCopying;
  const primaryActionDisabled =
    creationMode === "generate"
      ? isBusy ||
        !selectedEntry ||
        !selectedGuidelineVersion ||
        tagsLoading ||
        existingAnnotationVersionsLoading ||
        !!existingAnnotationVersionsError
      : isBusy ||
        !selectedGuidelineVersion ||
        tagsLoading ||
        existingAnnotationVersionsLoading ||
        !!existingAnnotationVersionsError ||
        copySourcesLoading ||
        !selectedCopySourceVersion;
  const primaryActionLabel =
    creationMode === "generate"
      ? (isGenerating ? t("ner.generating") : t("ner.generate"))
      : (isCopying ? t("ner.copying") : t("ner.useAsDraft"));
  const handlePrimaryAction =
    creationMode === "generate" ? handleGenerate : handleCopyDraft;

  return (
    <>
      <ModalShell
        title={t("ner.title")}
        onClose={handleClose}
        closeDisabled={isBusy}
        size="2xl"
        bodyClassName="max-h-[calc(90vh-138px)] space-y-6 overflow-y-auto px-6 py-4"
        footer={
          <div className="flex justify-end gap-3">
            <AppButton
              onClick={handleClose}
              disabled={isBusy}
              variant="secondary"
            >
              {result ? t("common.close") : t("common.cancel")}
            </AppButton>
            {!result ? (
              <AppButton
                onClick={handlePrimaryAction}
                disabled={primaryActionDisabled}
                variant="primary"
              >
                {primaryActionLabel}
              </AppButton>
            ) : null}
          </div>
        }
      >
        {/* lazy fix: if normalizedregestid === null then we use the shortform instead
            which will return an error upon the /review endpoint usage */}
        <NerGenerationForm
          t={t}
          regestId={effectiveRegestId}
          creationMode={creationMode}
          onCreationModeChange={(mode) => {
            setCreationMode(mode);
            setResult(null);
          }}
          selectedModel={selectedModel}
          modelOptions={modelOptions}
          onModelChange={setSelectedModel}
          modelSelectDisabled={
            isGenerating ||
            !!result?.success ||
            modelsLoading ||
            modelOptions.length === 0
          }
          modelsLoading={modelsLoading}
          modelsError={modelsError}
          unavailableModelProviders={unavailableModelProviders}
          selectedGuidelineVersion={selectedGuidelineVersion}
          onGuidelineVersionChange={setSelectedGuidelineVersion}
          tags={availableTags}
          guidelineSelectDisabled={
            tagsLoading ||
            existingAnnotationVersionsLoading ||
            availableTags.length === 0 ||
            isGenerating ||
            !!result?.success ||
            !!existingAnnotationVersionsError
          }
          tagsLoading={tagsLoading || existingAnnotationVersionsLoading}
          guidelineVersionsError={existingAnnotationVersionsError}
          minVersion={minVersion}
          onMinVersionChange={(value) => {
            setMinVersion(value);
            setIsMinVersionDirty(true);
          }}
          topN={topN}
          onTopNChange={setTopN}
          exampleLimit={exampleLimit}
          onExampleLimitChange={setExampleLimit}
          copySources={copySources}
          selectedCopySourceVersion={selectedCopySourceVersion}
          onCopySourceVersionChange={setSelectedCopySourceVersion}
          copySourcesLoading={copySourcesLoading}
          copySourcesError={copySourcesError}
          inputsDisabled={isBusy || !!result?.success}
          isGenerating={isGenerating}
          isCopying={isCopying}
          result={result}
          progress={progress}
          progressStep={progressStep}
        />
      </ModalShell>

      <AnnotationReviewDialog
        isOpen={shouldShowReviewDialog}
        onClose={handleReviewDialogClose}
        regestId={normalizedRegestId || regestId}
        annotationVersion={generatedVersion}
        labelGuidelineVersion={labelGuidelineVersion}
        labelGuidelineSource={labelGuidelineSource}
        branch={activeBranch}
        onRetry={handleReviewDialogRetry}
        onSuccess={handleReviewDialogSuccess}
        headerText={headerText}
        subentryTexts={subentryTexts}
      />
    </>
  );
};

export default NERGenerationDialog;
