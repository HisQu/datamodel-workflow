import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { createApiClient } from "../../api/client";
import { DEFAULT_ONTOLOGY_USER_PROMPT } from "../../config/defaultPrompts";
import { useGithubTags, normalizeTagVersion } from "../../hooks/useGithubTags";
import { useModelCatalog } from "../../hooks/useModelCatalog";
import { useOntologyGenerationState } from "../../hooks/useOntologyGenerationState";
import { useWorkflowRunner } from "../../hooks/useWorkflowRunner";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "../../ontologyBranch/branchUrls";
import {
  OntologyGeneratedData,
  OntologyGenerateStartResponse,
  OntologyProgressResponse,
  ContextModeCapabilities,
  ontologyVersionIdentity,
} from "../../types/ontologyContracts";
import { ApiError } from "../../utils/apiError";
import AppButton from "../ui/AppButton";
import ModalShell from "../ui/ModalShell";
import OntologyGenerationForm from "./OntologyGenerationForm";
import { normalizeRegestIdInput } from "../../utils/regestIdFormatter";

interface OntologyGenerationDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  currentAnnotationVersion?: string;
  onGenerationSuccess?: (data: OntologyGeneratedData, version: string) => void;
}

const OntologyGenerationDialog: React.FC<OntologyGenerationDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  currentAnnotationVersion,
  onGenerationSuccess,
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
    useCase: "ontology",
    noModelsError: t("ontologyGen.errors.noModels"),
    loadFailedError: t("ontologyGen.errors.modelsLoadFailed"),
  });

  const {
    tags: ontologyTags,
    loading: tagsLoading,
    error: tagsError,
    reload: reloadTags,
  } = useGithubTags({
    api,
    kind: "ontology",
    branch: activeBranch,
  });

  const latestOntologyVersion = normalizeTagVersion(ontologyTags[0]?.name || "");
  const availableOntologyVersions = useMemo(
    () => ontologyTags.map((tag) => normalizeTagVersion(tag.name)),
    [ontologyTags]
  );
  const [selectedOntologyVersion, setSelectedOntologyVersion] = useState("");
  const wasOpenRef = useRef(false);
  const latestOntologyVersionRef = useRef("");

  const normalizedRegestId = normalizeRegestIdInput(regestId);
  const [promptPreview, setPromptPreview] =
    useState<Partial<ContextModeCapabilities> | null>(null);
  const [promptPreviewLoading, setPromptPreviewLoading] = useState(false);

  useEffect(() => {
    latestOntologyVersionRef.current = latestOntologyVersion;
  }, [latestOntologyVersion]);

  useEffect(() => {
    setSelectedOntologyVersion((previous) => {
      if (
        previous &&
        availableOntologyVersions.length > 0 &&
        availableOntologyVersions.includes(previous)
      ) {
        return previous;
      }
      return latestOntologyVersion || "";
    });
  }, [availableOntologyVersions, latestOntologyVersion]);

  const {
    userPrompt,
    setUserPrompt,
    isGenerating,
    setIsGenerating,
    result,
    setResult,
    progress,
    setProgress,
    progressStep,
    setProgressStep,
    minExampleVersion,
    setMinExampleVersion,
    isMinExampleVersionDirty,
    setIsMinExampleVersionDirty,
    contextMode,
    setContextMode,
    contextCapabilities,
    setContextCapabilities,
    contextCapabilitiesLoading,
    setContextCapabilitiesLoading,
    contextCapabilitiesError,
    setContextCapabilitiesError,
    useOnlyExistingOntologyTerms,
    setUseOnlyExistingOntologyTerms,
    allowTextInterpretation,
    setAllowTextInterpretation,
    includeAnnotations,
    setIncludeAnnotations,
    resetGenerationState,
  } = useOntologyGenerationState({
    defaultPrompt: DEFAULT_ONTOLOGY_USER_PROMPT,
  });

  useEffect(() => {
    if (!isOpen) {
      wasOpenRef.current = false;
      return;
    }
    if (!wasOpenRef.current) {
      wasOpenRef.current = true;
      resetGenerationState(latestOntologyVersionRef.current);
    }
    void reloadTags();
    void reloadModels();
  }, [isOpen, reloadModels, reloadTags, resetGenerationState]);

  useEffect(() => {
    resetGenerationState("");
    wasOpenRef.current = false;
  }, [activeBranch, regestId, resetGenerationState]);

  useEffect(() => {
    if (latestOntologyVersion && !isMinExampleVersionDirty) {
      setMinExampleVersion(selectedOntologyVersion || latestOntologyVersion);
    }
  }, [
    isMinExampleVersionDirty,
    latestOntologyVersion,
    selectedOntologyVersion,
    setMinExampleVersion,
  ]);

  const loadContextModeCapabilities = useCallback(async () => {
    if (!selectedOntologyVersion || !selectedEntry) {
      setContextCapabilities(null);
      setContextCapabilitiesError(null);
      return;
    }

    if (selectedEntry.provider === "test") {
      setContextCapabilities(null);
      setContextCapabilitiesError(null);
      return;
    }

    try {
      setContextCapabilitiesLoading(true);
      setContextCapabilitiesError(null);

      const response = await api.get<any>(
        withBranchQuery(
          `/api/ontology/context-mode-capabilities?model_name=${encodeURIComponent(
            selectedEntry.provider_model_id
          )}&provider=${encodeURIComponent(selectedEntry.provider)}&ontology_version=${encodeURIComponent(selectedOntologyVersion)}`,
          activeBranch
        )
      );

      if (response?.success) {
        setContextCapabilities({
          can_use_full_ontology:
            typeof response.can_use_full_ontology === "boolean"
              ? response.can_use_full_ontology : null,
          estimated_ontology_tokens: Number(response.estimated_ontology_tokens || 0),
          threshold_tokens:
            typeof response.threshold_tokens === "number"
              ? response.threshold_tokens : null,
          context_window_tokens:
            typeof response.context_window_tokens === "number"
              ? response.context_window_tokens
              : null,
          context_window_source:
            typeof response.context_window_source === "string"
              ? response.context_window_source
              : undefined,
          token_count_source:
            typeof response.token_count_source === "string"
              ? response.token_count_source
              : undefined,
          context_exceeded: Boolean(response.context_exceeded),
          show_overflow_warning: Boolean(response.show_overflow_warning),
          overflow_warning_message:
            typeof response.overflow_warning_message === "string"
              ? response.overflow_warning_message
              : null,
        });
      } else {
        setContextCapabilities(null);
        setContextCapabilitiesError(
          response?.message || t("ontologyGen.errors.contextCapabilitiesFailed")
        );
      }
    } catch (err) {
      setContextCapabilities(null);
      setContextCapabilitiesError(
        err instanceof Error ? err.message : t("ontologyGen.errors.contextCapabilitiesFailed")
      );
    } finally {
      setContextCapabilitiesLoading(false);
    }
  }, [
    api,
    activeBranch,
    selectedOntologyVersion,
    selectedEntry,
    setContextCapabilities,
    setContextCapabilitiesError,
    setContextCapabilitiesLoading,
    t,
  ]);

  const loadPromptPreview = useCallback(async () => {
    if (!selectedOntologyVersion || !selectedEntry || !normalizedRegestId || !userPrompt.trim()) {
      setPromptPreview(null);
      return;
    }
    if (selectedEntry.provider === "test") {
      setPromptPreview(null);
      return;
    }

    try {
      setPromptPreviewLoading(true);
      setPromptPreview(null);
      const response = await api.post<any>("/api/ontology/prompt-preview", {
        regest_id: normalizedRegestId,
        ontology_identity: ontologyVersionIdentity(
          activeBranch,
          selectedOntologyVersion
        ),
        user_input: userPrompt,
        min_example_version: minExampleVersion,
        model_name: selectedEntry.provider_model_id,
        provider: selectedEntry.provider,
        context_mode: contextMode,
        include_annotations: includeAnnotations,
        use_only_existing_ontology_terms: useOnlyExistingOntologyTerms,
        allow_text_interpretation: allowTextInterpretation,
      });

      if (response?.success) {
        setPromptPreview({
          estimated_prompt_tokens:
            typeof response.estimated_prompt_tokens === "number"
              ? response.estimated_prompt_tokens
              : null,
          effective_prompt_tokens:
            typeof response.effective_prompt_tokens === "number"
              ? response.effective_prompt_tokens
              : null,
          prompt_estimate_source: "opa_stage1_prompt",
          estimate_kind:
            response.estimate_kind === "base_only" ||
            response.estimate_kind === "cached_rag" ||
            response.estimate_kind === "full_ontology" ||
            response.estimate_kind === "unavailable"
              ? response.estimate_kind
              : undefined,
          rag_cache_ready:
            typeof response.rag_cache_ready === "boolean" ? response.rag_cache_ready : null,
          live_ontology_retrieval_used:
            typeof response.live_ontology_retrieval_used === "boolean"
              ? response.live_ontology_retrieval_used
              : null,
          prompt_estimate_error: null,
          prompt_token_report:
            response.prompt_token_report && typeof response.prompt_token_report === "object"
              ? response.prompt_token_report
              : undefined,
        });
      } else {
        setPromptPreview({
          estimated_prompt_tokens: null,
          prompt_estimate_error:
            typeof response?.prompt_estimate_error === "string"
              ? response.prompt_estimate_error
              : response?.message || t("ontologyGen.errors.contextCapabilitiesFailed"),
        });
      }
    } catch (err) {
      setPromptPreview({
        estimated_prompt_tokens: null,
        prompt_estimate_error:
          err instanceof Error ? err.message : t("ontologyGen.errors.contextCapabilitiesFailed"),
      });
    } finally {
      setPromptPreviewLoading(false);
    }
  }, [
    activeBranch,
    api,
    contextMode,
    includeAnnotations,
    minExampleVersion,
    normalizedRegestId,
    selectedEntry,
    selectedOntologyVersion,
    t,
    allowTextInterpretation,
    useOnlyExistingOntologyTerms,
    userPrompt,
  ]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const timeout = window.setTimeout(() => {
      void loadContextModeCapabilities();
    }, 600);
    return () => window.clearTimeout(timeout);
  }, [isOpen, loadContextModeCapabilities]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const timeout = window.setTimeout(() => {
      void loadPromptPreview();
    }, 900);
    return () => window.clearTimeout(timeout);
  }, [isOpen, loadPromptPreview]);

  const handleClose = () => {
    setPromptPreview(null);
    setPromptPreviewLoading(false);
    resetGenerationState(latestOntologyVersion);
    setSelectedOntologyVersion(latestOntologyVersion);
    onClose();
  };

  const generateDisabledReason = useMemo(() => {
    if (isGenerating) {
      return null;
    }
    if (modelsLoading) {
      return t("ontologyGen.validation.modelsLoading");
    }
    if (tagsLoading) {
      return t("ontologyGen.validation.versionsLoading");
    }
    if (tagsError && !selectedOntologyVersion) {
      return tagsError;
    }
    if (includeAnnotations && !currentAnnotationVersion) {
      return t("ontologyGen.errors.annotationRequired");
    }
    if (!selectedEntry) {
      return t("ontologyGen.errors.modelRequired");
    }
    if (!selectedOntologyVersion) {
      return t("ontologyGen.errors.noOntologyVersion");
    }
    if (!userPrompt.trim()) {
      return t("ontologyGen.validation.promptRequired");
    }
    return null;
  }, [
    currentAnnotationVersion,
    includeAnnotations,
    isGenerating,
    modelsLoading,
    selectedEntry,
    selectedOntologyVersion,
    t,
    tagsError,
    tagsLoading,
    userPrompt,
  ]);

  const isGenerateDisabled =
    isGenerating ||
    (includeAnnotations && !currentAnnotationVersion) ||
    !selectedEntry ||
    !selectedOntologyVersion ||
    !userPrompt.trim() ||
    tagsLoading;

  const tryRecoverCompletedReview = useCallback(
    async (sessionId: string): Promise<boolean> => {
      if (sessionId) {
        try {
          const progressResponse = await api.get<OntologyProgressResponse>(
            `/api/ontology/progress/${sessionId}`
          );
          const terminalResult = progressResponse?.result;
          if (progressResponse?.success && terminalResult?.success && terminalResult?.data) {
            setResult({
              success: true,
              message: t("ontologyGen.success.openReview"),
            });
            onGenerationSuccess?.(terminalResult.data, selectedOntologyVersion);
            return true;
          }
        } catch (progressRecoveryError) {
          console.warn("Ontology progress recovery probe failed:", progressRecoveryError);
        }
      }

      try {
        const reviewResponse = await api.post<any>("/api/ontology/review", {
          regest_id: normalizedRegestId,
          version: selectedOntologyVersion,
          branch: activeBranch,
        });

        if (reviewResponse?.success) {
          if (reviewResponse?.data?.generation_placeholder) {
            setResult({
              success: false,
              message: t("generationPlaceholder.detailHint"),
            });
            return true;
          }
          setResult({
            success: true,
            message: t("ontologyGen.success.openReview"),
          });
          if (reviewResponse?.data) {
            onGenerationSuccess?.(reviewResponse.data, selectedOntologyVersion);
          }
          return true;
        }
      } catch (recoveryError) {
        console.warn("Ontology review recovery probe failed:", recoveryError);
      }

      return false;
    },
    [
      activeBranch,
      api,
      normalizedRegestId,
      onGenerationSuccess,
      selectedOntologyVersion,
      setResult,
      t,
    ]
  );

  const handleGenerate = async () => {
    if (!selectedEntry) {
      setResult({ success: false, message: t("ontologyGen.errors.modelRequired") });
      return;
    }

    if (includeAnnotations && !currentAnnotationVersion) {
      setResult({ success: false, message: t("ontologyGen.errors.annotationRequired") });
      return;
    }

    if (!selectedOntologyVersion) {
      setResult({ success: false, message: t("ontologyGen.errors.noOntologyVersion") });
      return;
    }

    try {
      setIsGenerating(true);
      setResult(null);
      setProgress(0);
      setProgressStep(t("ontologyGen.progress.starting"));

      const requestBody = {
        regest_id: normalizedRegestId,
        version: selectedOntologyVersion,
        annotation_version: includeAnnotations ? currentAnnotationVersion || "" : "",
        ontology_identity: ontologyVersionIdentity(
          activeBranch,
          selectedOntologyVersion
        ),
        user_input: userPrompt,
        min_example_version: minExampleVersion,
        model_name: selectedEntry.provider_model_id,
        provider: selectedEntry.provider,
        context_mode: contextMode,
        use_only_existing_ontology_terms: useOnlyExistingOntologyTerms,
        allow_text_interpretation: allowTextInterpretation,
        include_annotations: includeAnnotations,
      };

      const startRequestAbortController = new AbortController();
      const startRequestTimeout = window.setTimeout(() => {
        startRequestAbortController.abort();
      }, 90_000);

      const response = await api
        .post<OntologyGenerateStartResponse>(
          selectedEntry.provider === "test"
            ? "/api/ontology/generate_test"
            : "/api/ontology/generate",
          requestBody,
          {
          signal: startRequestAbortController.signal,
          }
        )
        .finally(() => {
          window.clearTimeout(startRequestTimeout);
        });

      if (!response?.success || !response.session_id) {
        setResult({
          success: false,
          message: response?.message || t("ontologyGen.errors.startFailed"),
        });
        return;
      }

      let pipelineResult: OntologyProgressResponse["result"] | null = null;
      const workflowTimeoutMs =
        Math.max(1, response.worker_timeout_seconds || 0) * 1000 + 60_000;
      const maxUnchangedRetries = Math.ceil(workflowTimeoutMs / 1000);
      try {
        pipelineResult = await runWorkflowWithEvents<OntologyProgressResponse["result"]>({
          kind: "ontology",
          sessionId: response.session_id,
          accessToken,
          fetchJSON,
          fetchProgress: () => api.get<any>(`/api/ontology/progress/${response.session_id}`),
          waitLiveStepLabel: t("ontologyGen.progress.waitLive"),
          processingStepLabel: t("ontologyGen.progress.processing"),
          onProgress: (step, percent0to100) => {
            setProgress(percent0to100);
            setProgressStep(step);
          },
          maxUnchangedRetries,
          timeoutMs: workflowTimeoutMs,
        });
      } catch (pollError) {
        const pollMessage =
          pollError instanceof Error ? pollError.message.toLowerCase() : "";
        const isRecoverablePollingError =
          pollMessage.includes("stalled") ||
          pollMessage.includes("session lost") ||
          pollMessage.includes("expired") ||
          pollMessage.includes("completed but no result");

        if (isRecoverablePollingError && (await tryRecoverCompletedReview(response.session_id))) {
          return;
        }

        throw pollError;
      }

      if (!pipelineResult) {
        const recovered = await tryRecoverCompletedReview(response.session_id);
        if (recovered) {
          return;
        }
      }

      if (pipelineResult?.success && !pipelineResult.data) {
        const recovered = await tryRecoverCompletedReview(response.session_id);
        if (recovered) {
          return;
        }
      }

      if (pipelineResult?.success) {
        if (pipelineResult.data) {
          onGenerationSuccess?.(pipelineResult.data, selectedOntologyVersion);
          return;
        }
        setResult({
          success: true,
          message: pipelineResult.message || t("ontologyGen.success.created"),
        });
        return;
      }

      setResult({
        success: false,
        message: pipelineResult?.message || t("ontologyGen.errors.pipelineFailed"),
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        const recovered = await tryRecoverCompletedReview("");
        if (recovered) {
          return;
        }
      }

      const isAbortError =
        err instanceof Error &&
        (err.name === "AbortError" || err.message.toLowerCase().includes("aborted"));
      setResult({
        success: false,
        message: isAbortError
          ? t("ontologyGen.errors.startTimeout")
          : err instanceof Error
            ? err.message
            : t("ontologyGen.errors.unknown"),
      });
    } finally {
      setIsGenerating(false);
    }
  };

  if (!isOpen) {
    return null;
  }

  const mergedContextCapabilities = contextCapabilities
    ? {
        ...contextCapabilities,
        ...(promptPreview || {}),
      }
    : contextCapabilities;

  return (
    <ModalShell
      title={t("ontologyGen.title")}
      onClose={handleClose}
      closeDisabled={isGenerating}
      size="2xl"
      bodyClassName="flex-1 space-y-6 overflow-y-auto px-6 py-4"
      footer={
        <div className="flex items-center justify-between gap-3">
          <div className="app-help-text min-h-[1.25rem]">
            {(!result || !result.success) && generateDisabledReason
              ? t("ontologyGen.validation.disabledHint", { reason: generateDisabledReason })
              : null}
          </div>
          <div className="flex justify-end gap-3">
            <AppButton
              type="button"
              onClick={handleClose}
              disabled={isGenerating}
              variant="secondary"
            >
              {result ? t("common.close") : t("common.cancel")}
            </AppButton>
            {(!result || !result.success) && (
              <AppButton
                type="button"
                onClick={handleGenerate}
                disabled={isGenerateDisabled}
                variant="primary"
              >
                {isGenerating ? t("ontologyGen.generating") : t("ontologyGen.generate")}
              </AppButton>
            )}
          </div>
        </div>
      }
    >
      <OntologyGenerationForm
        t={t}
        regestId={normalizedRegestId || regestId}
        currentAnnotationVersion={currentAnnotationVersion}
        includeAnnotations={includeAnnotations}
        onIncludeAnnotationsChange={setIncludeAnnotations}
        selectedModel={selectedModel}
        onSelectedModelChange={setSelectedModel}
        modelOptions={modelOptions}
        modelsLoading={modelsLoading}
        modelsError={modelsError}
        unavailableModelProviders={unavailableModelProviders}
        isGenerating={isGenerating}
        result={result}
        contextMode={contextMode}
        onContextModeChange={setContextMode}
        contextCapabilitiesLoading={contextCapabilitiesLoading}
        promptPreviewLoading={promptPreviewLoading}
        contextCapabilitiesError={contextCapabilitiesError}
        contextCapabilities={mergedContextCapabilities}
        useOnlyExistingOntologyTerms={useOnlyExistingOntologyTerms}
        onUseOnlyExistingOntologyTermsChange={setUseOnlyExistingOntologyTerms}
        allowTextInterpretation={allowTextInterpretation}
        onAllowTextInterpretationChange={setAllowTextInterpretation}
        selectedOntologyVersion={selectedOntologyVersion}
        onSelectedOntologyVersionChange={setSelectedOntologyVersion}
        availableOntologyVersions={availableOntologyVersions}
        tagsLoading={tagsLoading}
        tagsError={tagsError}
        minExampleVersion={minExampleVersion}
        onMinExampleVersionChange={(value) => {
          setMinExampleVersion(value);
          setIsMinExampleVersionDirty(true);
        }}
        userPrompt={userPrompt}
        onUserPromptChange={setUserPrompt}
        progress={progress}
        progressStep={progressStep}
      />
    </ModalShell>
  );
};

export default OntologyGenerationDialog;
