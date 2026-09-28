import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { briefDocumentRevision } from "../../types/documentRef";
import { createThreadApi } from "../../threads/api";
import { discoveredSourceDocuments } from "../../threads/search";
import { AnnotationDraft, AssessedArtifact, CQQuestion, DatamodelDraft, StageCheckpoint, StageReviewDetail, StageReviewGate,
  VerificationArtifact } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import { ArtifactProposalDetails } from "./ArtifactDraftReview";
import CQProposalDetails from "./CQProposalDetails";
import { DraftCheckStatus, ReportDetails } from "./DraftReviewDetails";
import { ModelProposalDetails } from "./ModelDraftReview";
import { AssessmentDetails, VerificationDetails } from "./ReportDraftReview";
import ThreadDraftEditor from "./ThreadDraftEditor";
import SearchReceiptList from "./SearchReceiptList";

interface Props {
  api: ApiClient;
  threadId: string;
  gate: StageReviewGate;
  busy: boolean;
  onReload?: () => void | Promise<void>;
  onOpenDocument?: (documentId: string) => void;
  priorSourceDocuments?: Record<string, string>;
  onDecision: (decision: "continue" | "changes_requested", reason?: string) => Promise<boolean>;
}

type DraftStage = NonNullable<DatamodelDraft["stages"]>[number];
const readOnly = () => {};

function FrozenAnnotation({ proposal, source }: { proposal: AnnotationDraft;
  source: StageReviewDetail["annotation_sources"][number] }) {
  const { t } = useTranslation();
  return <>
    <ThreadDraftEditor title={t("threads.header")} text={source.header.text}
      entities={proposal.header} labels={source.allowed_labels} editable={false} onChange={readOnly} />
    {proposal.subentries.map((entities, index) => <ThreadDraftEditor key={index}
      title={t("threads.subentry", { number: index + 1 })}
      text={source.subentries[index]?.text ?? ""} entities={entities}
      labels={source.allowed_labels} editable={false} onChange={readOnly} />)}
  </>;
}

export function StageOutput({ checkpoint, annotationSource, sourceDocuments = {}, onOpenDocument }: { checkpoint: StageCheckpoint;
  annotationSource?: StageReviewDetail["annotation_sources"][number];
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void }) {
  const { t } = useTranslation();
  const stage = checkpoint.stage;
  const proposal = stage.proposal;
  const details = proposal && typeof proposal === "object" ? proposal as Record<string, unknown> : {};
  const summary = typeof details.summary === "string" ? details.summary : "";
  const kind = stage.proposal_kind;
  const evidenceDocuments = { ...discoveredSourceDocuments([stage.transcript]), ...sourceDocuments };
  return <div>
    {stage.source_id && <p className="threads-hint">{t("threads.stageReviewSource", { id: stage.source_id })}</p>}
    {summary && kind !== "assessment" && <p>{summary}</p>}
    <DraftCheckStatus report={stage.report} passedText={t("threads.stageReviewChecksPassed")}
      needsWorkText={t("threads.stageReviewChecksNeedWork")} />
    {(kind === "tbox" || kind === "abox" || kind === "shacl") &&
      <ArtifactProposalDetails kind={kind} proposal={proposal as DraftStage["proposal"]}
        sourceDocuments={evidenceDocuments} onOpenDocument={onOpenDocument} />}
    {kind === "verification" && <VerificationDetails value={proposal as VerificationArtifact} />}
    {kind === "assessment" && <AssessmentDetails value={proposal as AssessedArtifact} />}
    {(kind === "cq" || kind === "plan") && <CQProposalDetails
      questions={details.questions as CQQuestion[] | undefined}
      unresolved={details.unresolved as string[] | undefined} />}
    {kind === "model" && <ModelProposalDetails model={proposal as DraftStage["proposal"]}
      candidate={stage.candidate as DraftStage["candidate"]}
      sourceDocuments={evidenceDocuments} onOpenDocument={onOpenDocument} />}
    {kind === "annotation" && annotationSource &&
      <FrozenAnnotation proposal={proposal as AnnotationDraft} source={annotationSource} />}
    <SearchReceiptList transcript={stage.transcript} onOpenDocument={onOpenDocument} />
    <ReportDetails title={t("threads.stageReviewExactOutput")} report={proposal} />
    <ReportDetails title={t("threads.stageReviewCheckpointDetails")} report={checkpoint} />
  </div>;
}

function matchesGate(detail: StageReviewDetail, attemptId: string, stageId: string,
  checkpointItemId: string, checkpointSha256: string): boolean {
  const terminal = detail.stage_leaves?.at(-1);
  return Array.isArray(detail.bound_inputs) && Array.isArray(detail.source_refs) &&
    Array.isArray(detail.annotation_sources) && detail.gate?.attempt_id === attemptId && detail.gate.stage_id === stageId &&
    detail.gate.checkpoint_item_id === checkpointItemId &&
    detail.gate.checkpoint_sha256 === checkpointSha256 &&
    terminal?.checkpoint_sha256 === checkpointSha256 && terminal.stage.stage_id === stageId;
}

export default function StageReviewPanel({ api, threadId, gate, busy, onReload, onOpenDocument,
  priorSourceDocuments = {}, onDecision }: Props) {
  const { t } = useTranslation();
  const [detail, setDetail] = useState<StageReviewDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [retry, setRetry] = useState(0);
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const { attempt_id: attemptId, stage_id: stageId, checkpoint_item_id: checkpointItemId,
    checkpoint_sha256: checkpointSha256 } = gate;
  const evidenceDocuments = { ...priorSourceDocuments,
    ...Object.fromEntries((detail?.source_refs ?? []).map(source =>
      [source.source_id, source.document.document_id])) };
  useEffect(() => {
    let current = true;
    setDetail(null); setLoading(true); setError(null);
    void createThreadApi(api).stageReview(threadId).then(result => {
      if (!current) return;
      if (!matchesGate(result, attemptId, stageId, checkpointItemId, checkpointSha256)) throw new Error("stage_review_stale");
      setDetail(result);
    }).catch(cause => { if (current) setError(cause instanceof Error ? cause : new Error("stage_review_failed")); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [api, threadId, attemptId, stageId, checkpointItemId, checkpointSha256, retry]);
  const decide = async (decision: "continue" | "changes_requested") => {
    if (submitting || busy || !detail || (decision === "changes_requested" && !reason.trim())) return;
    setSubmitting(true);
    try { await onDecision(decision, reason.trim() || undefined); }
    finally { setSubmitting(false); }
  };
  const leaves = detail?.stage_leaves ?? [];
  return <section className="threads-review threads-model-review" aria-label={t("threads.stageReviewTitle")}>
    <div className="threads-section-heading"><h3>{t("threads.stageReviewTitle")}</h3>
      <span>{gate.stage_id} <code title={checkpointSha256}>{checkpointSha256.slice(0, 12)}</code></span></div>
    {loading && <p role="status">{t("threads.stageReviewLoading")}</p>}
    {error && <p role="alert" className="threads-error">{error.message === "stage_review_stale" ?
      t("threads.stageReviewStale") : error.message === "stage_review_failed" ? t("threads.actionFailed") : error.message} <AppButton size="xs"
      onClick={() => { void Promise.resolve(onReload?.()).finally(() => setRetry(value => value + 1)); }}>
        {t("threads.retry")}</AppButton></p>}
    {detail && <>
      <p className="threads-hint">{t("threads.stageReviewScope")}</p>
      {detail.bound_inputs.length > 0 && <><h4>{t("threads.stageReviewInputs")}</h4>
        <ul className="threads-evidence">{detail.bound_inputs.map(input => <li key={input.port}>
          {t(`threads.recipePort.${input.port}`, { defaultValue: input.port })}: {input.kind} <strong>{input.producer_id}</strong>
          <code title={input.sha256}>{input.sha256.slice(0, 12)}</code>
          <ReportDetails title={t("threads.stageReviewExactInput")} report={input.proposal} />
        </li>)}</ul></>}
      {detail.source_refs.length > 0 && <><h4>{t("threads.stageReviewSources")}</h4>
        <ul className="threads-evidence">{detail.source_refs.map(source => <li key={source.source_id}>
          <strong>{source.document.document_id}</strong> · <span title={source.document.revision}>
            {briefDocumentRevision(source.document.revision)}</span>
        </li>)}</ul>
        <ReportDetails title={t("threads.stageReviewExactSources")} report={detail.source_refs} />
      </>}
      <h4>{t("threads.stageReviewOutput")}</h4>
      {leaves.map(leaf => <StageOutput key={`${leaf.stage.stage_id}:${leaf.stage.source_id ?? ""}:${leaf.checkpoint_sha256}`}
        checkpoint={leaf} annotationSource={detail.annotation_sources.find(source => source.source_id === leaf.stage.source_id)}
        sourceDocuments={evidenceDocuments}
        onOpenDocument={onOpenDocument} />)}
      <label className={FORM_LABEL_CLASS} htmlFor="stage-review-reason">{t("threads.stageReviewReason")}</label>
      <textarea id="stage-review-reason" className={FORM_CONTROL_CLASS} value={reason}
        onChange={event => setReason(event.target.value)} disabled={busy || submitting} rows={2} maxLength={16000} />
      <div className="threads-actions">
        <AppButton variant="primary" disabled={busy || submitting} onClick={() => void decide("continue")}>
          {t("threads.stageReviewContinue")}</AppButton>
        <AppButton disabled={busy || submitting || !reason.trim()} onClick={() => void decide("changes_requested")}>
          {t("threads.stageReviewChanges")}</AppButton>
      </div>
    </>}
  </section>;
}
