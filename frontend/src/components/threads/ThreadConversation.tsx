import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { AssessedArtifact, isArtifactDraft, isReportDraft, isReviewArtifactKind, selectedArtifactStage, selectedReportStage,
  selectedModelStage, sourceDocumentsForDraft, StageCheckpoint, Thread, ThreadItem, VerificationArtifact } from "../../threads/types";
import { getThreadWorkspace, threadWorkspaceGeneration, updateThreadWorkspace } from "../../threads/workspaceMemory";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import ModelDraftReview from "./ModelDraftReview";
import CQDraftReview from "./CQDraftReview";
import ArtifactDraftReview from "./ArtifactDraftReview";
import ReportDraftReview from "./ReportDraftReview";
import { StageOutput } from "./StageReviewPanel";
import ExtractionDraftReview from "./ExtractionDraftReview";
import CQDecisionHistory from "./CQDecisionHistory";
import SelectedCQEvidence from "./SelectedCQEvidence";
import SelectedAnnotationEvidence from "./SelectedAnnotationEvidence";
import SelectedSavedArtifactEvidence from "./SelectedSavedArtifactEvidence";
import SearchReceiptList from "./SearchReceiptList";
import ThreadDraftProvenance from "./ThreadDraftProvenance";
import { checkpointSourceDocumentsByRun } from "../../threads/search";
import { ApiClient } from "../../api/client";

interface Props {
  api?: ApiClient;
  thread: Thread;
  items: ThreadItem[];
  ownerId: string;
  busy: boolean;
  onAddMessage: (text: string) => Promise<boolean>;
  onOpenDocument?: (documentId: string) => void;
  onOpenThread?: (threadId: string) => void;
  children?: React.ReactNode;
}

function itemTime(value: string, locale: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });
}

export default function ThreadConversation({ api, thread, items, ownerId, busy, onAddMessage, onOpenDocument,
  onOpenThread, children }: Props) {
  const { t, i18n } = useTranslation();
  const [draft, setDraft] = useState(() => getThreadWorkspace(ownerId, thread.branch, thread._id).draft);
  const scrollRef = useRef<HTMLDivElement>(null);
  const initialized = useRef(false);
  const mounted = useRef(true);
  const nearBottom = useRef(getThreadWorkspace(ownerId, thread.branch, thread._id).nearBottom);
  const ordered = useMemo(() => [...items].sort((left, right) => left.sequence - right.sequence), [items]);
  const checkpointDocuments = useMemo(() => checkpointSourceDocumentsByRun(ordered), [ordered]);
  const attemptsById = useMemo(() => new Map<string, ThreadItem>(items.filter(item => item.type === "attempt")
    .map(item => [item.item_id, item] as const)), [items]);
  const lastSequence = ordered.length ? ordered[ordered.length - 1].sequence : 0;
  const canPost = thread.status === "needs_input" || thread.status === "needs_review" || thread.status === "failed";
  useEffect(() => () => { mounted.current = false; }, []);

  useLayoutEffect(() => {
    const element = scrollRef.current;
    if (!element || !ordered.length) return;
    const saved = getThreadWorkspace(ownerId, thread.branch, thread._id);
    element.scrollTop = !initialized.current || nearBottom.current ?
      (saved.nearBottom ? element.scrollHeight : saved.scrollTop) : saved.scrollTop;
    initialized.current = true;
  }, [lastSequence, ordered.length, ownerId, thread.branch, thread._id]);

  const rememberScroll = () => {
    const element = scrollRef.current;
    if (!element) return;
    nearBottom.current = element.scrollHeight - element.clientHeight - element.scrollTop < 80;
    updateThreadWorkspace(ownerId, thread.branch, thread._id, {
      scrollTop: element.scrollTop, nearBottom: nearBottom.current,
    });
  };
  const post = async () => {
    const text = draft.trim();
    if (!text) return;
    const generation = threadWorkspaceGeneration();
    const saved = await onAddMessage(text);
    if (saved && generation === threadWorkspaceGeneration()) {
      nearBottom.current = true;
      if (mounted.current) setDraft("");
      updateThreadWorkspace(ownerId, thread.branch, thread._id, { draft: "", nearBottom: true });
    }
  };

  return <section className="threads-conversation" aria-label={t("threads.conversation")}>
    <div className="threads-timeline" ref={scrollRef} onScroll={rememberScroll}>
      <ol>{ordered.map(item => {
        const time = itemTime(item.created_at, i18n.language);
        if (item.type === "user_message") return <li className="threads-message" key={item.item_id}>
          <div className="threads-message-meta"><strong>{t("threads.you")}</strong><time dateTime={item.created_at}>{time}</time></div>
          <p>{item.body.text}</p>
        </li>;
        if (item.type === "cq_decision") return <CQDecisionHistory key={item.item_id} item={item}
          onOpenThread={onOpenThread} />;
        if (item.type === "attempt" && (item.body.prepared?.inputs?.selected_cqs ||
          item.body.prepared?.inputs?.selected_annotations?.length ||
          item.body.prepared?.inputs?.selected_artifacts?.length)) return <li className="threads-activity" key={item.item_id}>
          <details><summary>{t("threads.item.attempt")}<time dateTime={item.created_at}>{time}</time></summary>
            {item.body.prepared.inputs.selected_cqs &&
              <SelectedCQEvidence selection={item.body.prepared.inputs.selected_cqs} />}
            {!!item.body.prepared.inputs.selected_annotations?.length &&
              <SelectedAnnotationEvidence annotations={item.body.prepared.inputs.selected_annotations} />}
            {!!item.body.prepared.inputs.selected_artifacts?.length &&
              <SelectedSavedArtifactEvidence artifacts={item.body.prepared.inputs.selected_artifacts} />}
        </details></li>;
        if (item.type === "stage_checkpoint") {
          const checkpoint = item.body as unknown as StageCheckpoint;
          return <li className="threads-artifact" key={item.item_id}><details>
            <summary>{t("threads.stageReviewCheckpoint", { id: checkpoint.stage?.stage_id ?? "?" })}
              {checkpoint.stage?.source_id ? ` · ${checkpoint.stage.source_id}` : ""}
              <time dateTime={item.created_at}>{time}</time></summary>
            {checkpoint.stage && <StageOutput checkpoint={checkpoint}
              sourceDocuments={checkpointDocuments.get(checkpoint.run_id)} onOpenDocument={onOpenDocument} />}
          </details></li>;
        }
        if (item.type === "draft") {
          const modelling = item.body.content?.kind === "datamodel" ? item.body.content : null;
          const cqs = item.body.content?.kind === "cqs" ? item.body.content : null;
          const artifact = isArtifactDraft(item.body.content) ? item.body.content : null;
          const assessed = isReportDraft(item.body.content) ? item.body.content : null;
          const extraction = item.body.content?.kind === "extraction" ? item.body.content : null;
          const reportProposal = assessed ? selectedReportStage(assessed)?.proposal : undefined;
          const verification = assessed?.kind === "verification" ? reportProposal as unknown as VerificationArtifact | undefined : undefined;
          const assessment = assessed?.kind === "assessment" ? reportProposal as unknown as AssessedArtifact | undefined : undefined;
          const sourceDocuments = modelling || cqs || artifact || extraction ? sourceDocumentsForDraft(item, attemptsById) : {};
          const searchStages = (modelling ?? cqs ?? artifact ?? assessed)?.stages ?? [];
          const report = item.body.content?.report;
          const humanEdit = modelling ? item.body.human_model_edit : undefined;
          const revision = typeof item.body.revision === "number" ? item.body.revision : null;
          const heading = <>{t(humanEdit ? "threads.humanModelCorrection" : "threads.draftActivity",
            { revision: revision ?? "?" })} ·
            {report ? (cqs ?
              (report.valid ? t("threads.cqChecksPassed") : t("threads.cqChecksNeedWork")) : modelling ?
              (report.valid ? t("threads.modelChecksPassed") : t("threads.modelChecksNeedWork")) : artifact ?
              (report.valid ? t("threads.artifactChecksPassed") : t("threads.artifactChecksNeedWork")) : assessed ?
              (report.valid ? t(`threads.reportComputed.${assessed.kind}`) : t(`threads.reportNeedsWork.${assessed.kind}`)) : extraction ?
              (report.valid ? t("threads.extractionChecksPassed") : t("threads.extractionChecksNeedWork")) :
              (report.valid ? t("threads.validDraft") : t("threads.invalidDraft"))) : t("threads.draftSaved")}
            <time dateTime={item.created_at}>{time}</time></>;
          return <li className="threads-artifact" key={item.item_id}>
            {!humanEdit && (modelling ?? cqs ?? artifact ?? assessed)?.assistant_messages?.filter(message => message.text.trim()).map((message, index) =>
              <div className="threads-message threads-assistant-message" key={`${message.stage_id}-${index}`}>
                <div className="threads-message-meta"><strong>{t("threads.assistant")}</strong>
                  <span>{message.stage_id}{message.source_id ? ` · ${message.source_id}` : ""}</span>
                  <time dateTime={item.created_at}>{time}</time></div>
                {message.text_origin === "raw_response" ? <details><summary>{t("threads.rawAssistantResponse")}</summary><pre>{message.text}</pre></details> :
                  <p>{message.text}</p>}
                {message.truncated && <small>{t("threads.assistantSummaryTruncated")}</small>}
              </div>)}
            {extraction ? <details><summary>{heading}</summary>
              {item.item_id === thread.current_draft?.item_id ? <p>{extraction.proposal?.summary || t("threads.extractionNoProposal")}</p> :
                <ExtractionDraftReview content={extraction} revision={revision ?? undefined} reviewed busy={busy}
                  sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument} />}
            </details> : cqs ? <details><summary>{heading}</summary>
              {item.item_id === thread.current_draft?.item_id ? <p>{t("threads.cqDraftSaved")}</p> :
                <CQDraftReview content={cqs} revision={revision ?? undefined} />}
            </details> : assessed ? <details><summary>{heading}</summary>
              {item.item_id === thread.current_draft?.item_id ? <p>{verification ?
                t("threads.verificationOutcome", { status: t(`threads.verificationStatus.${verification.status}`),
                  scope: t(`threads.verificationScope.${verification.scope}`, { defaultValue: verification.scope }) }) :
                assessment?.assessment?.summary || t("threads.draftSaved")}</p> :
                <ReportDraftReview content={assessed} revision={revision ?? undefined} />}
            </details> : artifact ? <details><summary>{heading}</summary>
              {item.item_id === thread.current_draft?.item_id ?
                <p>{selectedArtifactStage(artifact)?.proposal?.summary || t("threads.draftSaved")}</p> :
                <ArtifactDraftReview content={artifact} revision={revision ?? undefined}
                  sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument} />}
            </details> : modelling ? <details><summary>{heading}</summary>
              {humanEdit && <>
                <p>{t("threads.humanModelChangedFields")}: {humanEdit.changed_fields.map(field =>
                  t(`threads.modelRdfField.${field}`)).join(", ")}</p>
                <details><summary>{t("threads.workflowExactProvenance")}</summary>
                  <p>{t("threads.humanModelParent")}: <code>{humanEdit.parent_draft_item_id}</code> ·
                    {" "}{t("threads.revision", { revision: humanEdit.parent_draft_revision })}</p>
                  <p>{t("threads.humanModelParentHash")}: <code className="break-all">{humanEdit.parent_output_sha256}</code></p>
                  {humanEdit.evidence_documents.map((document, index) => <p key={`${document.document_id}:${index}`}>
                    {t("threads.workflowExamplePrimary")}: <code className="break-all">{JSON.stringify(document)}</code>
                  </p>)}
                </details>
              </>}
              {item.item_id === thread.current_draft?.item_id ?
                <p>{selectedModelStage(modelling)?.proposal?.summary || t("threads.draftSaved")}</p> :
                <ModelDraftReview content={modelling} revision={revision ?? undefined}
                  sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument} />}
            </details> : report?.issues?.length ?
            <details><summary>{heading}</summary><ul>{report.issues.map((issue, index) =>
              <li key={index}>{issue.location}: {issue.message}</li>)}</ul></details> :
            <div className="threads-activity-line">{heading}</div>}
            {api && thread.task === "datamodel" && revision !== null &&
              (modelling || cqs || artifact || assessed) &&
              <ThreadDraftProvenance api={api} ownerId={ownerId} threadId={thread._id}
                draftItemId={item.item_id} revision={revision} />}
            {searchStages.map(stage => <SearchReceiptList key={stage.stage_id}
              transcript={stage.transcript} onOpenDocument={onOpenDocument} />)}
          </li>;
        }
        const stageReview = item.type === "stage_review" ? item.body.request as
          { stage_id?: string; decision?: "continue" | "changes_requested"; reason?: string | null } | undefined : undefined;
        const heading = <>{item.type === "stage_review" ?
          `${t("threads.stageReviewHistory")} · ${t(`threads.stageReviewDecision.${stageReview?.decision ?? ""}`)}` :
          t(`threads.item.${item.type}`, { defaultValue: item.type })}<time dateTime={item.created_at}>{time}</time></>;
        const detail = item.type === "status" ? String(item.body.to ?? "") :
          item.type === "stage_review" ? `${stageReview?.stage_id ?? ""}${stageReview?.reason ? ` · ${stageReview.reason}` : ""}` :
          item.type === "artifact_review" ? `${isReviewArtifactKind(item.body.artifact_kind) ?
            `${t(`threads.artifactKind.${item.body.artifact_kind}`)} · ` : ""}${t(`threads.reviewDecision.${String(item.body.decision ?? "")}`)}` :
          item.type === "model_review" || item.type === "cq_review" || item.type === "extraction_review" ?
            t(`threads.reviewDecision.${String(item.body.decision ?? "")}`) :
          item.type === "carry_forward" ? t("threads.carriedFromThread", { id: String(item.body.source_thread_id ?? "") }) :
          item.type === "attempt" && item.body.prepared?.document ?
            `${item.body.prepared.document.document_id} · ${item.body.prepared.document.revision}` : "";
        return <li className="threads-activity" key={item.item_id}>{detail ?
          <details><summary>{heading}</summary><p>{detail}</p></details> :
          <div className="threads-activity-line">{heading}</div>}</li>;
      })}</ol>
    </div>
    {children}
    {canPost && <div className="threads-message-composer">
      <label htmlFor="threads-message-input">{t("threads.addMessage")}</label>
      <textarea id="threads-message-input" className={FORM_CONTROL_CLASS} rows={3} maxLength={16000}
        value={draft} disabled={busy} onChange={event => {
          setDraft(event.target.value);
          updateThreadWorkspace(ownerId, thread.branch, thread._id, { draft: event.target.value });
        }} />
      <div className="threads-actions"><AppButton variant="primary" disabled={busy || !draft.trim()} onClick={post}>{t("threads.saveMessage")}</AppButton>
        <span className="threads-hint">{thread.task === "datamodel" || thread.task === "extraction" ? t("threads.modelMessageOnly") : t("threads.messageOnly")}</span></div>
    </div>}
  </section>;
}
