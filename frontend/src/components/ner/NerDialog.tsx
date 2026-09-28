import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { createApiClient } from "../../api/client";
import { normalizeTagVersion, useGithubTags } from "../../hooks/useGithubTags";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import { normalizeRegestIdInput } from "../../utils/regestIdFormatter";
import AppButton from "../ui/AppButton";
import LoadingIndicator from "../ui/LoadingIndicator";
import ModalShell from "../ui/ModalShell";
import StatusMessage from "../ui/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_ERROR_TEXT_CLASS, FORM_HELP_TEXT_CLASS,
  FORM_LABEL_WITH_SPACING_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import AnnotationReviewDialog from "./AnnotationReviewDialog";

interface CopySourceOption {
  version: string;
  created_at?: string | null;
  header_entity_count: number;
  subentry_entity_count: number;
}
interface ExistingAnnotationVersion { version: string; generation_placeholder?: boolean }
interface Props {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  onStartAnnotationThread: () => void;
  currentGuidelineVersion?: string;
  headerText?: string;
  subentryTexts?: Record<string, string>;
  onDataUpdate?: (context?: { source: "annotation-accept"; regestId: string; version: string }) => Promise<void>;
  reviewFromUrl?: boolean;
  reviewVersionFromUrl?: string;
  onWorkflowStateChange?: (state: "none" | "ner-review", payload?: { reviewVersion?: string }) => void;
}

/** Historical version copying and review; new generation lives in record threads. */
export default function NerDialog({ isOpen, onClose, regestId, onStartAnnotationThread, currentGuidelineVersion,
  headerText, subentryTexts, onDataUpdate, reviewFromUrl = false,
  reviewVersionFromUrl = "", onWorkflowStateChange }: Props) {
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const { t } = useTranslation();
  const api = useMemo(() => createApiClient(fetchJSON), [fetchJSON]);
  const { tags, loading: tagsLoading, error: tagsError, reload: reloadTags } = useGithubTags({
    api, kind: "annotation", branch: activeBranch,
  });
  const [selectedGuidelineVersion, setSelectedGuidelineVersion] = useState("");
  const [existingVersions, setExistingVersions] = useState<ExistingAnnotationVersion[]>([]);
  const [versionsLoading, setVersionsLoading] = useState(false);
  const [versionsError, setVersionsError] = useState<string | null>(null);
  const [copySources, setCopySources] = useState<CopySourceOption[]>([]);
  const [selectedCopySourceVersion, setSelectedCopySourceVersion] = useState("");
  const [copySourcesLoading, setCopySourcesLoading] = useState(false);
  const [copySourcesError, setCopySourcesError] = useState<string | null>(null);
  const [isCopying, setIsCopying] = useState(false);
  const [result, setResult] = useState<{ success: boolean; message: string } | null>(null);
  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [reviewVersion, setReviewVersion] = useState("");
  const [reviewGuidelineVersion, setReviewGuidelineVersion] = useState("");
  const wasOpen = useRef(false);
  const versionsRequest = useRef(0);
  const sourcesRequest = useRef(0);
  const copyOperation = useRef(0);
  const retryToThread = useRef(false);
  const normalizedRegestId = normalizeRegestIdInput(regestId);
  const effectiveRegestId = normalizedRegestId || regestId;
  const availableTags = useMemo(() => {
    const existing = new Set(existingVersions.map(version => normalizeTagVersion(version.version)));
    return tags.filter(tag => !existing.has(normalizeTagVersion(tag.name)));
  }, [existingVersions, tags]);

  useEffect(() => {
    if (!isOpen) { wasOpen.current = false; return; }
    if (!wasOpen.current) { wasOpen.current = true; void reloadTags(); }
  }, [isOpen, reloadTags]);
  useEffect(() => {
    copyOperation.current += 1;
    retryToThread.current = false;
    setIsCopying(false);
    setSelectedGuidelineVersion(""); setExistingVersions([]); setVersionsError(null);
    setCopySources([]); setSelectedCopySourceVersion(""); setCopySourcesError(null);
    setReviewDialogOpen(false); setReviewVersion(""); setReviewGuidelineVersion(""); setResult(null);
  }, [regestId, activeBranch]);
  useEffect(() => () => { copyOperation.current += 1; }, []);
  useEffect(() => {
    if (!isOpen || !effectiveRegestId) {
      versionsRequest.current += 1;
      setExistingVersions([]); setVersionsLoading(false); setVersionsError(null);
      return;
    }
    const request = ++versionsRequest.current;
    setVersionsLoading(true); setVersionsError(null);
    void api.get<{ success?: boolean; data?: { versions?: ExistingAnnotationVersion[] };
      error?: string; message?: string }>(
      `/api/ner/versions/${encodeURIComponent(effectiveRegestId)}?branch=${encodeURIComponent(activeBranch)}`
    ).then(response => {
      if (request !== versionsRequest.current) return;
      if (response.success) setExistingVersions(response.data?.versions || []);
      else { setExistingVersions([]); setVersionsError(response.error || response.message ||
        t("ner.errors.annotationVersionsLoadFailed")); }
    }).catch(error => {
      if (request === versionsRequest.current) {
        setExistingVersions([]); setVersionsError(error instanceof Error ? error.message :
          t("ner.errors.annotationVersionsLoadFailed"));
      }
    }).finally(() => { if (request === versionsRequest.current) setVersionsLoading(false); });
    return () => { versionsRequest.current += 1; };
  }, [api, activeBranch, effectiveRegestId, isOpen, t]);
  useEffect(() => {
    if (!availableTags.length) { setSelectedGuidelineVersion(""); return; }
    setSelectedGuidelineVersion(previous => availableTags.some(tag => tag.name === previous) ? previous :
      availableTags.find(tag => normalizeTagVersion(tag.name) === normalizeTagVersion(currentGuidelineVersion || ""))
        ?.name || availableTags[0].name);
  }, [availableTags, currentGuidelineVersion]);
  useEffect(() => {
    if (!isOpen || !selectedGuidelineVersion || !effectiveRegestId || reviewFromUrl) {
      sourcesRequest.current += 1;
      setCopySources([]); setSelectedCopySourceVersion(""); setCopySourcesLoading(false); setCopySourcesError(null);
      return;
    }
    const request = ++sourcesRequest.current;
    setCopySourcesLoading(true); setCopySourcesError(null);
    void api.get<{ success?: boolean; data?: { versions?: CopySourceOption[] };
      error?: string; message?: string }>(
      `/api/ner/copy-sources/${encodeURIComponent(effectiveRegestId)}?branch=${encodeURIComponent(activeBranch)}` +
      `&target_version=${encodeURIComponent(normalizeTagVersion(selectedGuidelineVersion))}`
    ).then(response => {
      if (request !== sourcesRequest.current) return;
      if (!response.success) {
        setCopySources([]); setSelectedCopySourceVersion("");
        setCopySourcesError(response.error || response.message || t("ner.errors.copySourcesLoadFailed"));
        return;
      }
      const sources = response.data?.versions || [];
      setCopySources(sources);
      setSelectedCopySourceVersion(previous => sources.some(source => source.version === previous) ? previous :
        sources[0]?.version || "");
    }).catch(error => {
      if (request === sourcesRequest.current) {
        setCopySources([]); setSelectedCopySourceVersion("");
        setCopySourcesError(error instanceof Error ? error.message : t("ner.errors.copySourcesLoadFailed"));
      }
    }).finally(() => { if (request === sourcesRequest.current) setCopySourcesLoading(false); });
    return () => { sourcesRequest.current += 1; };
  }, [api, activeBranch, effectiveRegestId, isOpen, reviewFromUrl, selectedGuidelineVersion, t]);

  const copyDraft = async () => {
    if (!selectedGuidelineVersion || !selectedCopySourceVersion || isCopying) return;
    const operation = ++copyOperation.current;
    setIsCopying(true); setResult(null);
    const targetVersion = normalizeTagVersion(selectedGuidelineVersion);
    try {
      const response = await api.post<{ success?: boolean; message?: string; error?: string;
        data?: { version?: string } }>("/api/ner/copy-draft", {
        regest_id: effectiveRegestId, source_version: selectedCopySourceVersion,
        target_version: targetVersion, branch: activeBranch,
      });
      if (operation !== copyOperation.current) return;
      if (!response.success) {
        setResult({ success: false, message: response.error || response.message || t("ner.errors.copyDraftFailed") });
        return;
      }
      const version = response.data?.version || targetVersion;
      setResult({ success: true, message: response.message || t("ner.success.copyDraftReady") });
      setReviewVersion(version); setReviewGuidelineVersion(targetVersion); setReviewDialogOpen(true);
      onWorkflowStateChange?.("ner-review", { reviewVersion: version });
    } catch (error) {
      if (operation === copyOperation.current) setResult({ success: false,
        message: error instanceof Error ? error.message : t("ner.errors.copyDraftFailed") });
    } finally { if (operation === copyOperation.current) setIsCopying(false); }
  };
  const closeReview = () => {
    setReviewDialogOpen(false); setReviewVersion(""); setReviewGuidelineVersion(""); setResult(null);
    onWorkflowStateChange?.("none");
  };
  const finishReviewClose = () => {
    if (retryToThread.current) {
      retryToThread.current = false;
      setReviewDialogOpen(false);
      onStartAnnotationThread();
      return;
    }
    closeReview();
  };
  const reviewSuccess = async (action: "accept" | "reject") => {
    const acceptedVersion = reviewVersion || reviewVersionFromUrl;
    closeReview(); onClose();
    if (action === "accept" && acceptedVersion) await onDataUpdate?.({
      source: "annotation-accept", regestId: effectiveRegestId, version: acceptedVersion,
    });
    else if (action === "reject") await onDataUpdate?.();
  };
  const close = () => { copyOperation.current += 1; retryToThread.current = false;
    setIsCopying(false); closeReview(); onClose(); };
  if (!isOpen) return null;
  const reviewOpen = reviewFromUrl || reviewDialogOpen;
  const matchingReviewTag = tags.find(tag => normalizeTagVersion(tag.name) ===
    normalizeTagVersion(reviewVersionFromUrl));
  const labelGuidelineSource = reviewGuidelineVersion ? "selected" : reviewVersionFromUrl ?
    matchingReviewTag ? "annotation-version" : currentGuidelineVersion ? "document-current" : "unknown" : "unknown";
  const labelGuidelineVersion = reviewGuidelineVersion || (reviewVersionFromUrl ? matchingReviewTag ?
    normalizeTagVersion(matchingReviewTag.name) : normalizeTagVersion(currentGuidelineVersion || "") : "");
  const disabled = isCopying || tagsLoading || versionsLoading || Boolean(versionsError) ||
    copySourcesLoading || !selectedGuidelineVersion || !selectedCopySourceVersion;
  return <>
    {!reviewOpen && <ModalShell title={t("ner.title")} onClose={close} closeDisabled={isCopying} size="2xl"
      bodyClassName="max-h-[calc(90vh-138px)] space-y-6 overflow-y-auto px-6 py-4"
      footer={<div className="flex justify-end gap-3">
        <AppButton onClick={close} disabled={isCopying} variant="secondary">{t("common.cancel")}</AppButton>
        <AppButton onClick={copyDraft} disabled={disabled} variant="primary">
          {isCopying ? t("ner.copying") : t("ner.useAsDraft")}</AppButton>
      </div>}>
      <div><span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("ner.regestId")}</span>
        <div className="app-readonly-field">{effectiveRegestId}</div></div>
      <div><label htmlFor="guideline-select" className={FORM_LABEL_WITH_SPACING_CLASS}>
        {t("ner.guidelineVersion")}</label>
        <select id="guideline-select" className={FORM_SELECT_CLASS} value={selectedGuidelineVersion}
          onChange={event => setSelectedGuidelineVersion(event.target.value)}
          disabled={tagsLoading || versionsLoading || Boolean(versionsError) || isCopying || !availableTags.length}>
          <option value="">{t("ner.chooseVersion")}</option>
          {availableTags.map(tag => <option key={tag.name} value={tag.name}>{normalizeTagVersion(tag.name)}</option>)}
        </select>
        {(tagsLoading || versionsLoading) && <p className={FORM_HELP_TEXT_CLASS}>{t("ner.loadingVersions")}</p>}
        {(tagsError || versionsError) && <p className={FORM_ERROR_TEXT_CLASS}>{tagsError || versionsError}</p>}
        {!tagsLoading && !versionsLoading && !tagsError && !versionsError && !availableTags.length &&
          <p className={FORM_HELP_TEXT_CLASS}>{t("ner.noAvailableGuidelineVersions")}</p>}
      </div>
      <div><label htmlFor="copy-source-version" className={FORM_LABEL_WITH_SPACING_CLASS}>
        {t("ner.sourceVersion")}</label>
        <select id="copy-source-version" className={FORM_CONTROL_CLASS} value={selectedCopySourceVersion}
          onChange={event => setSelectedCopySourceVersion(event.target.value)}
          disabled={isCopying || copySourcesLoading || !copySources.length}>
          <option value="">{t("ner.chooseSourceVersion")}</option>
          {copySources.map(source => <option key={source.version} value={source.version}>
            {t("ner.sourceVersionOption", { version: source.version.startsWith("v") ? source.version :
              `v${source.version}`, count: source.header_entity_count + source.subentry_entity_count })}
          </option>)}
        </select>
        {copySourcesLoading && <p className={FORM_HELP_TEXT_CLASS}>{t("ner.loadingCopySources")}</p>}
        {copySourcesError && <p className={FORM_ERROR_TEXT_CLASS}>{copySourcesError}</p>}
        {!copySourcesLoading && !copySourcesError && !copySources.length &&
          <p className={FORM_HELP_TEXT_CLASS}>{t("ner.noCopySources")}</p>}
      </div>
      {isCopying && <LoadingIndicator label={t("ner.copying")} className="justify-start py-0" />}
      {result && <StatusMessage tone={result.success ? "success" : "error"}
        title={t(result.success ? "ner.result.success" : "ner.result.error")}>{result.message}</StatusMessage>}
    </ModalShell>}
    <AnnotationReviewDialog isOpen={reviewOpen} onClose={finishReviewClose}
      regestId={effectiveRegestId} annotationVersion={reviewVersion || reviewVersionFromUrl}
      labelGuidelineVersion={labelGuidelineVersion} labelGuidelineSource={labelGuidelineSource}
      branch={activeBranch} onRetry={() => { retryToThread.current = !reviewDialogOpen; }} onSuccess={reviewSuccess}
      headerText={headerText} subentryTexts={subentryTexts} />
  </>;
}
