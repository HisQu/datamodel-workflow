import React, { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { createThreadApi, threadErrorMessage } from "../../threads/api";
import { ExtractionCandidate, Thread, ThreadItem } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import GenerationModelPicker from "./GenerationModelPicker";
import { ModelSelection } from "../../types/modelCatalog";

interface Props {
  api: ApiClient;
  ownerId?: string | null;
  thread: Thread;
  items: ThreadItem[];
  ready: boolean;
  reasons: string[];
  savedReady?: boolean;
  savedReasons?: string[];
  busy: boolean;
  onRun: (selection: ModelSelection, documentId: string, intentItemId: string,
    candidateSha256: string) => Promise<void>;
}

export default function ExtractionRunPanel({ api, ownerId = null, thread, items, ready, reasons,
  savedReady = true, savedReasons = [], busy, onRun }: Props) {
  const { t } = useTranslation();
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const [candidate, setCandidate] = useState<ExtractionCandidate | null>(null);
  const [candidateError, setCandidateError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [candidateRefresh, setCandidateRefresh] = useState(0);
  const modelDraft = thread.model_draft;
  const candidateAvailable = modelDraft ? savedReady : ready;
  const availabilityReasons = modelDraft ? savedReasons : reasons;
  const [documentId, setDocumentId] = useState(thread.documents[0]?.document_id ?? "");
  const linkedIds = useMemo(() => thread.documents.map(document => document.document_id), [thread.documents]);
  useEffect(() => { if (!linkedIds.includes(documentId)) setDocumentId(linkedIds[0] ?? ""); }, [documentId, linkedIds]);
  useEffect(() => {
    let current = true;
    setCandidate(null); setCandidateError(null); setLoading(true);
    if (!candidateAvailable) { setLoading(false); return () => { current = false; }; }
    void threadApi.extractionCandidate(modelDraft).then(value => {
      if (current) setCandidate(value);
    })
      .catch(error => { if (current) setCandidateError(threadErrorMessage(error) ?? t("threads.extractionCandidateFailed")); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [threadApi, candidateAvailable, modelDraft, t, candidateRefresh]);
  const refreshCandidate = () => {
    setCandidate(null); setCandidateError(null); setLoading(true);
    setCandidateRefresh(value => value + 1);
  };
  const ordered = useMemo(() => [...items].sort((a, b) => a.sequence - b.sequence), [items]);
  const latestMessage = [...ordered].reverse().find(item => item.type === "user_message");
  const correctionAnchor = [...ordered].reverse().find(item =>
    item.type === "attempt" || item.type === "draft" || item.type === "extraction_review");
  const needsCorrection = Boolean(correctionAnchor && (!latestMessage || latestMessage.sequence <= correctionAnchor.sequence));
  const unavailable = !candidateAvailable || candidateError || candidate?.reason || candidate?.ready === false;

  return <section className="threads-generation" aria-label={t("threads.extractionRun")}>
    <h3>{t("threads.extractionRun")}</h3>
    <p className="threads-hint">{t("threads.extractionDraftNotice")}</p>
    {modelDraft && <p className="threads-notice">{t("threads.extractionUsesModelDraft", {
      thread: modelDraft.model_thread_id, revision: modelDraft.draft_revision,
    })}</p>}
    {latestMessage && <p className="threads-effective-intent"><strong>{t("threads.effectiveMessage")}</strong> {latestMessage.body.text}</p>}
    {needsCorrection && <p className="threads-notice">{t("threads.saveCorrectionFirst")}</p>}
    <label className={FORM_LABEL_CLASS} htmlFor="threads-extraction-source">{t("threads.extractionSource")}</label>
    <select id="threads-extraction-source" className={FORM_SELECT_CLASS} value={documentId}
      onChange={event => setDocumentId(event.target.value)} disabled={busy}>
      {linkedIds.map(id => <option key={id} value={id}>{id}</option>)}
    </select>
    {loading && <p role="status">{t("threads.extractionLoadingCandidate")}</p>}
    {unavailable && <div role="alert" className="threads-notice"><p>{t("threads.extractionUnavailable")}</p>
      {candidateError && <p>{candidateError}</p>}
      {candidate?.reason && <p>{t(`threads.extractionReason.${candidate.reason}`, { defaultValue: candidate.reason })}</p>}
      {availabilityReasons.length > 0 && <ul>{availabilityReasons.map(reason => <li key={reason}>
        {t(`threads.extractionReason.${reason}`, { defaultValue: reason })}</li>)}</ul>}</div>}
    {candidate?.ready && <p className="threads-hint">{t("threads.extractionCandidateSummary", {
      hash: candidate.candidate_sha256.slice(0, 12), count: candidate.cq_count,
    })}</p>}
    {candidateAvailable && <AppButton size="sm" onClick={refreshCandidate} disabled={busy || loading}>
      {t("threads.refreshCandidate")}</AppButton>}
    <GenerationModelPicker api={api} useCase="ontology" allowPersonal ownerId={ownerId} selectId="threads-extraction-model" busy={busy}
      buttonLabel={t("threads.startExtraction")}
      disabled={loading || Boolean(unavailable) || needsCorrection || !latestMessage || !documentId}
      onGenerate={selection => latestMessage && candidate?.ready ?
        onRun(selection, documentId, latestMessage.item_id, candidate.candidate_sha256) : Promise.resolve()} />
  </section>;
}
