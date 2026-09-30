import { isAttemptItem, selectedModelStage } from "../../threads/types";
import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { AnnotationDraft, AnnotationEntity, CQDecisionRequest, ContinuationPreview, currentDraftReview, draftReviewDecision, hasCurrentDraftReview, isArtifactDraft, isReportDraft, PreparePublicationRequest, PublicationPreparation, PublicationReadiness, preparedSourceDocumentsForDraft, selectedArtifactStage, selectedReportStage, sourceDocumentsForDraft, Thread, ThreadItem } from "../../threads/types";
import AppButton from "../ui/AppButton";
import ThreadConversation from "./ThreadConversation";
import ThreadDraftEditor from "./ThreadDraftEditor";
import ThreadAnnotationDownload from "./ThreadAnnotationDownload";
import ModelDraftReview from "./ModelDraftReview";
import ModelDraftEditor from "./ModelDraftEditor";
import type { ModelRdfCorrection } from "../../threads/types";
import CQDraftReview from "./CQDraftReview";
import ArtifactDraftReview from "./ArtifactDraftReview";
import ReportDraftReview from "./ReportDraftReview";
import CQDecisionEditor from "./CQDecisionEditor";
import ExtractionDraftReview from "./ExtractionDraftReview";
import ExtractionPilotPanel from "./ExtractionPilotPanel";
import { ApiClient } from "../../api/client";
import ThreadContinuationPanel from "./ThreadContinuationPanel";
import ThreadPublicationPanel from "./ThreadPublicationPanel";
import ThreadStatusBadge from "./ThreadStatusBadge";
import RecipeControl from "./RecipeControl";
import StageReviewPanel from "./StageReviewPanel";
import { PersonalRecipeChoice, RecipeSet } from "../../threads/recipes";
import { checkpointSourceDocumentsByRun } from "../../threads/search";
import { createThreadApi, threadErrorMessage } from "../../threads/api";

interface Props {
  api?: ApiClient;
  thread: Thread;
  items: ThreadItem[];
  ownerId: string;
  loading: boolean;
  busy: boolean;
  error: string | null;
  conflict: boolean;
  onRetryLoad: () => void | Promise<void>;
  onEdit: (draft: AnnotationDraft) => Promise<boolean>;
  onAccept: () => Promise<void>;
  onShareExample?: (expectedAcceptedRevision: number) => Promise<boolean>;
  onRetry: () => Promise<void>;
  onStatus: (action: "cancel" | "reject") => Promise<void>;
  onGenerateSaved: () => void;
  onContinueModel?: () => Promise<void>;
  onPreviewContinuation?: () => Promise<ContinuationPreview>;
  onCompact?: () => Promise<void>;
  onContinueNew?: () => Promise<void>;
  publicationReady?: boolean;
  publicationReason?: string;
  onPublicationReadiness?: () => Promise<PublicationReadiness>;
  onPreparePublication?: (request: PreparePublicationRequest) => Promise<PublicationPreparation>;
  onPublishPublication?: (request: { expected_revision: number; draft_item_id: string; draft_revision: number;
    expected_head_sha: string; acknowledgement_sha256: string; operation_id: string; version: string }) =>
    Promise<{ commit_sha: string; tag: string }>;
  onReviewModel?: (decision: "reviewed" | "changes_requested") => Promise<void>;
  onEditModel?: (rdf: ModelRdfCorrection) => Promise<boolean>;
  onStageReview?: (decision: "continue" | "changes_requested", reason?: string) => Promise<boolean>;
  onSaveCQ?: (request: CQDecisionRequest) => Promise<boolean>;
  onReviewExtraction?: (decision: "reviewed" | "changes_requested") => Promise<void>;
  onDiscussExtractionModel?: (evidenceIndex: number, reason: string, stillCurrent: () => boolean) => Promise<void>;
  onAddMessage: (text: string) => Promise<boolean>;
  onOpenDocument?: (documentId: string) => void;
  onOpenThread?: (threadId: string) => void;
  onTryExtraction?: (documentIds: string[], intent: string) => void;
  onOpenExtractionBatch?: () => void;
  generationPanel?: (recipe: PersonalRecipeChoice | null, recipePending: boolean,
    explicitExampleMax: number | null, activeRecipe: RecipeSet | null) => React.ReactNode;
}

function cloneDraft(draft: AnnotationDraft): AnnotationDraft {
  return { header: draft.header.map(entity => ({ ...entity })),
    subentries: draft.subentries.map(section => section.map(entity => ({ ...entity }))) };
}

export default function ThreadDetail({ api, thread, items, ownerId, loading, busy, error, conflict, onRetryLoad,
  onEdit, onAccept, onShareExample, onRetry, onStatus, onGenerateSaved, onContinueModel, onPreviewContinuation,
  onCompact, onContinueNew, publicationReady, publicationReason, onPublicationReadiness,
  onPreparePublication, onPublishPublication, onReviewModel, onEditModel, onSaveCQ, onReviewExtraction, onDiscussExtractionModel,
  onAddMessage, onOpenDocument, onOpenThread, onTryExtraction, onOpenExtractionBatch, generationPanel,
  onStageReview }: Props) {
  const { t } = useTranslation();
  const pendingGate = thread.pending_stage_review ?? null;
  const checkpointDocuments = useMemo(() => checkpointSourceDocumentsByRun(items), [items]);
  const draftItem = pendingGate ? undefined : [...items].reverse().find(item => item.type === "draft" && item.item_id === thread.current_draft?.item_id);
  const content = draftItem?.type === "draft" ? draftItem.body.content : undefined;
  const savedDraft = thread.task === "annotation" && content && !("kind" in content) ? content?.draft : undefined;
  const modelDraft = thread.task === "datamodel" && content && "kind" in content && content.kind === "datamodel" ? content : null;
  const cqDraft = thread.task === "datamodel" && content && "kind" in content && content.kind === "cqs" ? content : null;
  const artifactDraft = thread.task === "datamodel" && isArtifactDraft(content) ? content : null;
  const reportDraft = thread.task === "datamodel" && isReportDraft(content) ? content : null;
  const independentDraft = artifactDraft ?? reportDraft;
  const extractionDraft = thread.task === "extraction" && content && "kind" in content && content.kind === "extraction" ? content : null;
  const carryItem = items.find(item => item.type === "carry_forward" && Boolean(item.body.context.extraction_exception));
  const exceptionContext = carryItem?.type === "carry_forward" ? carryItem.body.context : undefined;
  const exceptionSource = exceptionContext?.extraction_exception;
  const modelReview = currentDraftReview(thread, items, "model_review");
  const cqReview = currentDraftReview(thread, items, "cq_review");
  const artifactReview = independentDraft ? currentDraftReview(thread, items, "artifact_review",
    independentDraft.kind, independentDraft.selected_artifact_stage_id) : undefined;
  const independentStage = artifactDraft ? selectedArtifactStage(artifactDraft) :
    reportDraft ? selectedReportStage(reportDraft) : undefined;
  const extractionReviewRecorded = hasCurrentDraftReview(thread, items, "extraction_review");
  const modelStage = modelDraft ? selectedModelStage(modelDraft) : undefined;
  const shapeReviewText = (modelStage?.candidate?.shape_modules ?? []).map(file =>
    `${file.path}\n${file.content}`).join("\n\n") || modelStage?.proposal?.shapes || "";
  const attemptsById = useMemo(() => new Map(items.filter(isAttemptItem)
    .map(item => [item.item_id, item] as const)), [items]);
  const sourceDocuments = draftItem ? sourceDocumentsForDraft(draftItem, attemptsById) : {};
  const modelSourceIds = draftItem ? Array.from(new Set(Object.values(
    preparedSourceDocumentsForDraft(draftItem, attemptsById)))) : [];
  const shareCandidate = thread.task === "datamodel" && thread.status === "accepted" &&
    Boolean(thread.current_draft) && !pendingGate;
  const draftAttempt = draftItem?.type === "draft" ? attemptsById.get(draftItem.body.attempt_id) : undefined;
  const prepared = draftAttempt?.body.prepared;
  const modelIntent = draftAttempt?.body.prepared?.inputs?.intent ?? "";
  const extractionDefaultsReady = Boolean(modelSourceIds.length && modelIntent.trim());
  const report = content?.report;
  const [edit, setEdit] = useState<AnnotationDraft | null>(null);
  const [dirty, setDirty] = useState(false);
  const [recipe, setRecipe] = useState<PersonalRecipeChoice | null>(null);
  const [activeRecipe, setActiveRecipe] = useState<RecipeSet | null>(null);
  const [recipePending, setRecipePending] = useState(false);
  const [explicitExampleMax, setExplicitExampleMax] = useState<number | null>(null);
  const [shareState, setShareState] = useState<{
    eligible: boolean; shared: boolean; accepted_revision: number } | null>(null);
  const [shareError, setShareError] = useState<string | null>(null);
  const [shareLoading, setShareLoading] = useState(false);
  const shareRequest = useRef(0);
  const translate = useRef(t);
  translate.current = t;
  useEffect(() => {
    const request = ++shareRequest.current;
    setShareState(null); setShareError(null); setShareLoading(false);
    if (!api || !shareCandidate) return;
    setShareLoading(true);
    void createThreadApi(api).shareExampleState(thread._id).then(state => {
      if (request === shareRequest.current) setShareState(state);
    }).catch(cause => {
      if (request === shareRequest.current) setShareError(threadErrorMessage(cause) ?? translate.current("threads.actionFailed"));
    }).finally(() => { if (request === shareRequest.current) setShareLoading(false); });
    return () => { shareRequest.current += 1; };
  }, [api, ownerId, thread._id, thread.revision, thread.current_draft?.item_id,
    thread.current_draft?.revision, shareCandidate]);
  const shareModelExample = async () => {
    if (!api || !shareState || !onShareExample) return;
    const request = ++shareRequest.current;
    setShareLoading(true); setShareError(null);
    let succeeded = false;
    try { succeeded = await onShareExample(shareState.accepted_revision); }
    catch (cause) {
      if (request === shareRequest.current) setShareError(threadErrorMessage(cause) ?? t("threads.actionFailed"));
    }
    try {
      const state = await createThreadApi(api).shareExampleState(thread._id);
      if (request === shareRequest.current) setShareState(state);
    } catch (cause) {
      if (request === shareRequest.current && succeeded)
        setShareError(threadErrorMessage(cause) ?? t("threads.actionFailed"));
    } finally { if (request === shareRequest.current) setShareLoading(false); }
  };
  useEffect(() => { if (!dirty) setEdit(savedDraft ? cloneDraft(savedDraft) : null); }, [savedDraft, dirty]);
  const labels = useMemo(() => prepared?.allowed_labels ?? [], [prepared]);
  const canEditDraft = !pendingGate && (thread.status === "needs_input" || thread.status === "needs_review") && Boolean(thread.current_draft) && !busy;
  const updateSection = (index: number, entities: AnnotationEntity[]) => {
    setEdit(previous => {
      if (!previous) return previous;
      if (index === -1) return { ...previous, header: entities };
      return { ...previous, subentries: previous.subentries.map((section, current) => current === index ? entities : section) };
    });
    setDirty(true);
  };
  return <article className="threads-detail" aria-label={t("threads.detail")}>
    <div className="threads-section-heading"><h2>{thread.intent_preview || t("threads.untitled")}</h2>
      <ThreadStatusBadge status={thread.status} task={thread.task} /></div>
    {thread.status === "queued" && <p className="threads-notice">{thread.retry_at ? t("threads.retryAt", { time: new Date(thread.retry_at).toLocaleString() }) : t("threads.queued")}</p>}
    {thread.status === "running" && <p className="threads-notice">{t("threads.running")}</p>}
    {thread.status === "failed" && <p className="threads-error">{t("threads.failed")}{thread.last_error ? `: ${thread.last_error}` : ""}</p>}
    {thread.status === "needs_input" && thread.last_error === "connection_unavailable" &&
      <p className="threads-notice">{t("threads.connectionUnavailable")}</p>}
    {thread.status === "needs_input" && thread.last_error === "corpus_read_access_denied" &&
      <p className="threads-notice">{t("threads.corpusReadAccessDenied")}</p>}
    {loading && !items.length && <p role="status">{t("threads.loadingHistory")}</p>}
    {error && <div role="alert" className="threads-error">{error} <AppButton size="xs" onClick={onRetryLoad}>{t("threads.retry")}</AppButton></div>}
    {conflict && <p role="alert" className="threads-error">{t("threads.conflictPreserved")}</p>}
    {pendingGate && (api && onStageReview ? <StageReviewPanel key={`${ownerId}:${thread._id}:${pendingGate.checkpoint_item_id}`}
      api={api} threadId={thread._id} gate={pendingGate} busy={busy} onReload={onRetryLoad}
      onOpenDocument={onOpenDocument}
      priorSourceDocuments={checkpointDocuments.get(pendingGate.attempt_id)}
      onDecision={onStageReview} /> :
      <p className="threads-error">{t("threads.stageReviewUnavailable")}</p>)}
    {(exceptionSource?.source_thread_id || thread.continuation_source) && onOpenThread && <div className="threads-actions">
      <AppButton size="sm" title={exceptionSource?.draft_item_id}
        onClick={() => onOpenThread(exceptionSource?.source_thread_id || thread.continuation_source!.thread_id)}>
        {exceptionSource?.draft_item_id ? t("threads.openSourceExtractionDraft", {
          revision: exceptionSource.draft_revision,
        }) : t("threads.openPreviousConversation")}</AppButton>
    </div>}
    <div className="threads-actions threads-work-actions">
      {!pendingGate && thread.task === "annotation" && thread.status === "needs_input" && !thread.current_draft &&
        <AppButton variant="primary" onClick={onGenerateSaved} disabled={busy}>{t("threads.generateAction")}</AppButton>}
      {!pendingGate && thread.task === "datamodel" && ["accepted", "discarded", "cancelled"].includes(thread.status) &&
        <AppButton onClick={onContinueModel} disabled={busy || !onContinueModel}>{t("threads.continueModel")}</AppButton>}
      {!pendingGate && thread.task === "datamodel" && ["needs_input", "needs_review", "failed"].includes(thread.status) &&
        <AppButton variant="primary" onClick={onGenerateSaved} disabled={busy}>{t("threads.runWorkflow")}</AppButton>}
      {modelDraft && onTryExtraction && <AppButton onClick={() => onTryExtraction(
        modelSourceIds, modelIntent,
      )} disabled={busy || !modelDraft.report?.valid || !extractionDefaultsReady}>
        {t("threads.tryExtractionDraft")}</AppButton>}
      {thread.task === "extraction" && thread.status === "needs_input" &&
        <AppButton variant="primary" onClick={onGenerateSaved} disabled={busy}>{t("threads.extractionRun")}</AppButton>}
      {thread.task === "extraction" && thread.model_draft && onOpenExtractionBatch &&
        <AppButton onClick={onOpenExtractionBatch} disabled={busy}>{t("threads.draftBatchOpen")}</AppButton>}
      {!pendingGate && thread.status === "failed" && <AppButton onClick={onRetry} disabled={busy}>{t("threads.retryGeneration")}</AppButton>}
      {(thread.status === "queued" || thread.status === "running") &&
        <AppButton variant="danger" onClick={() => onStatus("cancel")} disabled={busy}>{t("threads.cancel")}</AppButton>}
      {!pendingGate && thread.task === "annotation" && (thread.status === "needs_review" || thread.status === "needs_input" || thread.status === "failed") && thread.current_draft &&
        <AppButton variant="danger" onClick={() => onStatus("reject")} disabled={busy}>{t("threads.reject")}</AppButton>}
    </div>
    {!pendingGate && (thread.task === "annotation" || thread.task === "datamodel") && api &&
      <RecipeControl api={api} task={thread.task} ownerId={ownerId} threadId={thread._id}
        projectId={thread.project_id ?? thread.documents[0]?.project_id ?? ""} branch={thread.branch} busy={busy}
        onChoiceChange={setRecipe} onPendingChange={setRecipePending}
        onActiveRecipeChange={setActiveRecipe}
        onExampleCountChange={setExplicitExampleMax} />}
    {!pendingGate && generationPanel?.(recipe, recipePending, explicitExampleMax, activeRecipe)}
    {thread.task === "extraction" && api && <ExtractionPilotPanel key={`${ownerId}:${thread._id}:${JSON.stringify(thread.model_draft)}`} api={api} thread={thread} busy={busy} />}
    {!pendingGate && thread.task !== "extraction" && onPreviewContinuation && onCompact && onContinueNew && !["queued", "running"].includes(thread.status) &&
      <ThreadContinuationPanel thread={thread} busy={busy} onPreview={onPreviewContinuation}
        onCompact={onCompact} onContinueNew={onContinueNew} />}
    {modelDraft && thread.status === "accepted" && (publicationReady ?
      onPublicationReadiness && onPreparePublication && onPublishPublication &&
        <ThreadPublicationPanel key={`${thread._id}:${thread.revision}:${thread.current_draft?.item_id}`}
          thread={thread} shapeReviewText={shapeReviewText} onReadiness={onPublicationReadiness}
          onPrepare={onPreparePublication} onPublish={onPublishPublication} /> :
      <p className="threads-hint">{publicationReason === "publication_repository_unconfigured" ?
        t("threads.publicationUnavailable") : publicationReason || t("threads.publicationUnavailable")}</p>)}
    {shareCandidate && (shareState?.eligible || shareError) && <div className="threads-actions">
      {shareState?.eligible && (shareState.shared ?
        <span className="threads-hint">{t("threads.modelSharedExample")}</span> :
        <AppButton onClick={shareModelExample} disabled={busy || shareLoading || !onShareExample}>
          {t(shareState.accepted_revision ? "threads.replaceModelExample" : "threads.shareModelExample")}</AppButton>)}
      {shareError && <span role="alert" className="threads-error">{shareError}</span>}
    </div>}
    <ThreadConversation api={api} thread={thread} items={items} ownerId={ownerId} busy={busy} onAddMessage={onAddMessage}
      onOpenThread={onOpenThread}
      onOpenDocument={onOpenDocument}>
    {!pendingGate && thread.task === "datamodel" && onSaveCQ &&
      <CQDecisionEditor api={api} thread={thread} items={items} busy={busy} onSave={onSaveCQ} />}
    {modelDraft && <><ModelDraftReview content={modelDraft} revision={thread.current_draft?.revision}
      reviewDecision={draftReviewDecision(modelReview)}
      sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument} />
      {["needs_review", "needs_input"].includes(thread.status) && onEditModel &&
        <ModelDraftEditor key={`${draftItem?.item_id}:${thread.current_draft?.revision}`}
          content={modelDraft} busy={busy} onSave={onEditModel} />}
      {!modelReview && ["needs_review", "needs_input"].includes(thread.status) && <div className="threads-actions">
        {thread.status === "needs_review" && <AppButton variant="primary" onClick={() => onReviewModel?.("reviewed")} disabled={busy || !onReviewModel || !modelDraft.report?.valid}>{t("threads.markReviewed")}</AppButton>}
        <AppButton onClick={() => onReviewModel?.("changes_requested")} disabled={busy || !onReviewModel}>{t("threads.requestChanges")}</AppButton>
        <span className="threads-hint">{t("threads.reviewDoesNotPublish")}</span>
      </div>}
    </>}
    {cqDraft && <><CQDraftReview content={cqDraft} revision={thread.current_draft?.revision}
      reviewDecision={draftReviewDecision(cqReview)} />
      {!cqReview && ["needs_review", "needs_input"].includes(thread.status) && <div className="threads-actions">
        {thread.status === "needs_review" && <AppButton variant="primary" onClick={() => onReviewModel?.("reviewed")}
          disabled={busy || !onReviewModel || !cqDraft.report?.valid}>{t("threads.markQuestionsReviewed")}</AppButton>}
        <AppButton onClick={() => onReviewModel?.("changes_requested")} disabled={busy || !onReviewModel}>
          {t("threads.requestChanges")}</AppButton>
        <span className="threads-hint">{t("threads.cqReviewNotice")}</span>
      </div>}
    </>}
    {independentDraft && <>{artifactDraft ? <ArtifactDraftReview content={artifactDraft}
      revision={thread.current_draft?.revision} reviewDecision={draftReviewDecision(artifactReview)}
      sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument} /> :
      <ReportDraftReview content={independentDraft} revision={thread.current_draft?.revision}
        reviewDecision={draftReviewDecision(artifactReview)} />}
      {!artifactReview && ["needs_review", "needs_input"].includes(thread.status) && <div className="threads-actions">
        {thread.status === "needs_review" && <AppButton variant="primary" onClick={() => onReviewModel?.("reviewed")}
          disabled={busy || !onReviewModel || !independentDraft.report?.valid || !independentStage?.report?.valid ||
            !independentStage.proposal}>{t("threads.markReviewed")}</AppButton>}
        <AppButton onClick={() => onReviewModel?.("changes_requested")} disabled={busy || !onReviewModel}>
          {t("threads.requestChanges")}</AppButton>
        <span className="threads-hint">{t(reportDraft ? "threads.reportReviewNotice" : "threads.artifactReviewNotice")}</span>
      </div>}
    </>}
    {extractionDraft && <ExtractionDraftReview key={`${ownerId}:${thread._id}:${thread.current_draft?.item_id}:${thread.current_draft?.revision}`}
      content={extractionDraft} revision={thread.current_draft?.revision}
      reviewed={extractionReviewRecorded} busy={busy} sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument}
      onReview={["needs_review", "needs_input"].includes(thread.status) ? onReviewExtraction : undefined}
      onDiscussModel={!["queued", "running"].includes(thread.status) ? onDiscussExtractionModel : undefined} />}
    {!pendingGate && edit && <section className="threads-review">
      <div className="threads-section-heading"><h3>{t("threads.draftReview")}</h3>
        <span>{t("threads.revision", { revision: thread.current_draft?.revision })}</span>
        {draftItem && <ThreadAnnotationDownload thread={thread} draftItem={draftItem}
          attemptItem={draftAttempt} disabled={dirty} />}</div>
      {prepared?.document && <p className="threads-hint">{t("threads.frozenTarget", { id: prepared.document.document_id, revision: prepared.document.revision })}</p>}
      {report && <div className={report.valid ? "threads-notice" : "threads-error"}>
        {report.valid ? t("threads.validDraft") : t("threads.invalidDraft")}
        {(report.issues?.length ?? 0) > 0 && <ul>{report?.issues?.map((issue, index) => <li key={index}>{issue.location}: {issue.message}</li>)}</ul>}
      </div>}
      <ThreadDraftEditor title={t("threads.header")} text={prepared?.header?.text ?? ""} entities={edit.header} labels={labels} editable={canEditDraft}
        onChange={entities => updateSection(-1, entities)} />
      {edit.subentries.map((entities, index) => <ThreadDraftEditor key={index} title={t("threads.subentry", { number: index + 1 })}
        text={prepared?.subentries?.[index]?.text ?? ""} entities={entities} labels={labels} editable={canEditDraft}
        onChange={next => updateSection(index, next)} />)}
      <div className="threads-actions">
        {canEditDraft && <AppButton variant="primary" onClick={() => onEdit(edit).then(saved => { if (saved) setDirty(false); })} disabled={!dirty}>{t("threads.saveDraft")}</AppButton>}
        {thread.status === "needs_review" && report?.valid && !dirty &&
          <AppButton variant="primary" onClick={onAccept} disabled={busy}>{t("threads.accept")}</AppButton>}
      </div>
    </section>}
    </ThreadConversation>
  </article>;
}
