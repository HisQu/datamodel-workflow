import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { createApiClient } from "../../api/client";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import { createThreadApi, currentThreadFromConflict, threadErrorMessage } from "../../threads/api";
import { ModelDraftRef, Thread, ThreadCapabilities, ThreadTask, WorkflowContextChoice } from "../../threads/types";
import { useThreadEvents } from "../../threads/useThreadEvents";
import { useThreadList } from "../../threads/useThreadList";
import AppButton from "../ui/AppButton";
import ThreadComposer from "./ThreadComposer";
import ThreadDetail from "./ThreadDetail";
import ThreadList from "./ThreadList";
import LinkedRecordsPanel from "./LinkedRecordsPanel";
import ModelGenerationPanel from "./ModelGenerationPanel";
import ExtractionRunPanel from "./ExtractionRunPanel";
import ThreadBatchPanel from "./ThreadBatchPanel";
import { setThreadWorkspaceOwner } from "../../threads/workspaceMemory";
import { PersonalRecipeChoice } from "../../threads/recipes";
import { ModelSelection } from "../../types/modelCatalog";
import "./threads.css";

interface Props {
  selectedDocumentId: string | null;
  onOpenDocument: (documentId: string) => void;
}

function threadId(): string {
  return `thread_${crypto.randomUUID().replace(/-/g, "")}`;
}

function requestedThreadTask(value: string | null): ThreadTask | undefined {
  return value === "annotation" || value === "datamodel" || value === "extraction" ? value : undefined;
}

export default function ThreadsInbox(props: Props) {
  const { userId, accountLoadFailed } = useAuth();
  const { t } = useTranslation();
  if (!userId) return <section className="threads-page app-main" aria-label={t("threads.title")}>
    <p role={accountLoadFailed ? "alert" : "status"}>
      {t(accountLoadFailed ? "threads.accountUnavailable" : "threads.loadingList")}
    </p>
  </section>;
  return <OwnerThreadsInbox key={userId} {...props} />;
}

function OwnerThreadsInbox({ selectedDocumentId, onOpenDocument }: Props) {
  const { t } = useTranslation();
  const { fetchJSON, userId } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const api = useMemo(() => createApiClient(fetchJSON), [fetchJSON]);
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const [params, setParams] = useSearchParams();
  const selectedId = params.get("thread");
  const filterDocumentId = params.get("thread_document") || undefined;
  const [composing, setComposing] = useState(() => params.get("new_thread") === "1");
  const [composerEntry, setComposerEntry] = useState<{ task?: ThreadTask; serial: number }>(() => ({
    task: params.get("new_thread") === "1" ? requestedThreadTask(params.get("new_thread_task")) : undefined,
    serial: 0,
  }));
  const [initialExtraction, setInitialExtraction] = useState<{
    documentIds: string[]; intent: string; task: "extraction"; modelDraft: ModelDraftRef;
  } | null>(null);
  const [batchSource, setBatchSource] = useState<{
    documentIds: string[]; intent: string; modelDraft: ModelDraftRef; ownerId: string | null;
  } | null>(null);
  const [generatingSaved, setGeneratingSaved] = useState(false);
  const [showMobileList, setShowMobileList] = useState(false);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [conflict, setConflict] = useState(false);
  const [capabilities, setCapabilities] = useState<ThreadCapabilities | null>(null);
  const previousBranch = useRef(activeBranch);
  const previousComposerDocument = useRef(filterDocumentId ?? selectedDocumentId);
  const previousSelectedId = useRef(selectedId);
  const pendingCreate = useRef<{ id: string; payload: string } | null>(null);
  const createInFlight = useRef(false);
  const acceptanceOperation = useRef<{ action: "accept" | "shareExample"; threadId: string;
    draftItemId: string; draftRevision: number; expectedAcceptedRevision: number; operationId: string } | null>(null);
  const noteOperation = useRef<{ threadId: string; text: string; messageId: string } | null>(null);
  const compactOperation = useRef<{ threadId: string; revision: number; id: string } | null>(null);
  const stageReviewOperation = useRef<{ payload: string; id: string } | null>(null);
  const continuationTarget = useRef<{ threadId: string; revision: number; id: string } | null>(null);
  const exceptionTarget = useRef<{ payload: string; id: string } | null>(null);
  const operationSerial = useRef(0);
  useEffect(() => () => {
    operationSerial.current += 1;
    pendingCreate.current = null;
  }, []);
  const viewContext = useRef("");
  viewContext.current = JSON.stringify([userId, activeBranch, selectedId, composing]);
  const isCurrent = (serial: number, context: string) => operationSerial.current === serial && viewContext.current === context;
  const list = useThreadList(threadApi, filterDocumentId, activeBranch);
  const events = useThreadEvents(threadApi, selectedId);
  const selectedCandidate = (events.thread?._id === selectedId ? events.thread : null) ??
    list.threads.find(thread => thread._id === selectedId) ?? null;
  const selected = selectedCandidate?.branch === activeBranch ? selectedCandidate : null;
  const selectedItems = events.thread?._id === selectedId ? events.items : [];
  useEffect(() => setThreadWorkspaceOwner(userId), [userId]);
  const upsertThread = list.upsert;
  useEffect(() => { if (events.thread) upsertThread(events.thread); }, [events.thread, upsertThread]);

  const setQuery = useCallback((changes: Record<string, string | null>, options?: { replace: boolean }) => {
    setParams(previous => {
      const next = new URLSearchParams(previous);
      Object.entries(changes).forEach(([key, value]) => value === null ? next.delete(key) : next.set(key, value));
      return next;
    }, options);
  }, [setParams]);
  const startComposerEntry = useCallback((task?: ThreadTask) =>
    setComposerEntry(previous => ({ task, serial: previous.serial + 1 })), []);
  useEffect(() => {
    if (params.get("new_thread") !== "1") return;
    operationSerial.current += 1;
    pendingCreate.current = null;
    setBusy(false);
    setComposing(true);
    startComposerEntry(requestedThreadTask(params.get("new_thread_task")));
    setGeneratingSaved(false);
    setInitialExtraction(null);
    setBatchSource(null);
    setQuery({ thread: null, new_thread: null, new_thread_task: null }, { replace: true });
  }, [params, setQuery, startComposerEntry]);
  useEffect(() => {
    const documentId = filterDocumentId ?? selectedDocumentId;
    if (previousComposerDocument.current === documentId) return;
    previousComposerDocument.current = documentId;
    if (params.get("new_thread") !== "1") {
      operationSerial.current += 1;
      pendingCreate.current = null;
      setBusy(false);
      setComposing(false);
      setComposerEntry(previous => ({ ...previous, task: undefined }));
    }
  }, [filterDocumentId, selectedDocumentId, params]);
  useEffect(() => {
    if (params.get("batch") !== "1") return;
    operationSerial.current += 1;
    setBusy(false);
    setComposing(false);
    setComposerEntry(previous => ({ ...previous, task: undefined }));
    setGeneratingSaved(false);
    setInitialExtraction(null);
  }, [params]);
  useEffect(() => { void threadApi.capabilities().then(setCapabilities).catch(() => setCapabilities(null)); }, [threadApi]);
  useEffect(() => {
    if (previousSelectedId.current === selectedId) return;
    previousSelectedId.current = selectedId;
    operationSerial.current += 1;
    setBusy(false);
  }, [selectedId]);
  useEffect(() => {
    if (previousBranch.current === activeBranch) return;
    previousBranch.current = activeBranch;
    operationSerial.current += 1;
    setBusy(false);
    setQuery({ thread: null });
    setComposing(false);
    setComposerEntry(previous => ({ ...previous, task: undefined }));
    setGeneratingSaved(false);
    setInitialExtraction(null);
    setBatchSource(null);
  }, [activeBranch, setQuery]);

  const select = (id: string) => {
    operationSerial.current += 1;
    setBusy(false);
    setShowMobileList(false);
    setComposing(false);
    setComposerEntry(previous => ({ ...previous, task: undefined }));
    setGeneratingSaved(false);
    setInitialExtraction(null);
    setBatchSource(null);
    setActionError(null);
    setConflict(false);
    setQuery({ thread: id, new_thread: null, new_thread_task: null, batch: null });
  };
  const begin = () => {
    operationSerial.current += 1;
    setBusy(false);
    setShowMobileList(false);
    pendingCreate.current = null;
    setComposing(true);
    startComposerEntry();
    setGeneratingSaved(false);
    setInitialExtraction(null);
    setBatchSource(null);
    setActionError(null);
    setQuery({ thread: null, new_thread: null, new_thread_task: null, batch: null });
  };
  const saveIntent = async (documentIds: string[], text: string, task: ThreadTask, modelDraft?: ModelDraftRef) => {
    if (createInFlight.current) return;
    createInFlight.current = true;
    const serial = ++operationSerial.current;
    const context = viewContext.current;
    const payload = JSON.stringify([documentIds, text, task, activeBranch, modelDraft]);
    if (pendingCreate.current?.payload !== payload) pendingCreate.current = { id: threadId(), payload };
    setBusy(true);
    setActionError(null);
    try {
      const thread = await threadApi.saveIntent({ thread_id: pendingCreate.current.id, document_ids: documentIds, branch: activeBranch, intent: text, task,
        ...(modelDraft ? { model_draft: modelDraft } : {}) });
      if (!isCurrent(serial, context)) return;
      pendingCreate.current = null;
      list.upsert(thread);
      await list.reload();
      if (isCurrent(serial, context)) select(thread._id);
    } catch (cause) {
      if (isCurrent(serial, context)) setActionError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    } finally { if (isCurrent(serial, context)) setBusy(false); createInFlight.current = false; }
  };
  const createLinkedThread = async (work: () => Promise<Thread>, stillCurrent: () => boolean = () => true) => {
    const serial = ++operationSerial.current;
    const context = viewContext.current;
    setBusy(true); setActionError(null); setConflict(false);
    try {
      const created = await work();
      if (!isCurrent(serial, context) || !stillCurrent()) return false;
      list.upsert(created);
      select(created._id);
      void list.reload();
      return true;
    } catch (cause) {
      if (!isCurrent(serial, context) || !stillCurrent()) return false;
      const current = currentThreadFromConflict(cause);
      if (current) { events.adopt(current); list.upsert(current); setConflict(true); void events.refresh(); }
      setActionError(threadErrorMessage(cause) ?? t("threads.actionFailed"));
      return false;
    } finally { if (isCurrent(serial, context)) setBusy(false); }
  };
  const mutate = async (work: () => Promise<Thread>): Promise<boolean> => {
    const serial = ++operationSerial.current;
    const context = viewContext.current;
    setBusy(true);
    setActionError(null);
    setConflict(false);
    try {
      const updated = await work();
      if (!isCurrent(serial, context)) return false;
      events.adopt(updated);
      list.upsert(updated);
      await events.refresh();
      void list.reload();
      return isCurrent(serial, context);
    } catch (cause) {
      if (!isCurrent(serial, context)) return false;
      const current = currentThreadFromConflict(cause);
      if (current) {
        events.adopt(current);
        list.upsert(current);
        setConflict(true);
        await events.refresh();
      }
      setActionError(threadErrorMessage(cause) ?? t("threads.actionFailed"));
      return false;
    } finally { if (isCurrent(serial, context)) setBusy(false); }
  };
  const generate = async (thread: Thread, targetDocumentId: string, selection: ModelSelection, recipe: PersonalRecipeChoice | null,
    contextChoice?: WorkflowContextChoice, preparedSha?: string) => {
    const success = await mutate(() => threadApi.generate(thread._id, {
      expected_revision: thread.revision, target_document_id: targetDocumentId, selection,
      ...(recipe ? { personal_prompt: recipe } : {}),
      ...(contextChoice ? { context_choice: contextChoice } : {}),
      ...(preparedSha ? { expected_prepared_sha256: preparedSha } : {}),
    }));
    if (success) setGeneratingSaved(false);
  };
  const generateModel = async (selection: ModelSelection, documentIds: string[],
    intentItemId: string, priorDraftItemId?: string, recipe?: PersonalRecipeChoice | null,
    contextChoice?: WorkflowContextChoice, preparedSha?: string, cqDecisionItemId?: string) => {
    if (!selected) return;
    const success = await mutate(() => threadApi.generateModel(selected._id, {
      expected_revision: selected.revision, selection, document_ids: documentIds,
      intent_item_id: intentItemId, ...(priorDraftItemId ? { prior_draft_item_id: priorDraftItemId } : {}),
      ...(recipe ? { personal_prompt: recipe } : {}),
      ...(contextChoice ? { context_choice: contextChoice } : {}),
      ...(preparedSha ? { expected_prepared_sha256: preparedSha } : {}),
      ...(cqDecisionItemId ? { cq_decision_item_id: cqDecisionItemId } : {}),
    }));
    if (success) setGeneratingSaved(false);
  };
  const extract = async (selection: ModelSelection, documentId: string,
    intentItemId: string, candidateSha256: string) => {
    if (!selected) return;
    const success = await mutate(async () => (await threadApi.extract(selected._id, {
      expected_revision: selected.revision, document_id: documentId, intent_item_id: intentItemId,
      candidate_sha256: candidateSha256, selection,
      ...(selected.model_draft ? { model_draft: selected.model_draft } : {}),
    })).thread);
    if (success) setGeneratingSaved(false);
  };
  const replaceDocuments = async (ids: string[], refreshIds: string[] = []) => {
    return selected ? mutate(() => threadApi.replaceDocuments(selected._id, selected.revision, ids, refreshIds)) : false;
  };
  const addNote = async (text: string): Promise<boolean> => {
    if (!selected) return false;
    if (noteOperation.current?.threadId !== selected._id || noteOperation.current?.text !== text) {
      noteOperation.current = { threadId: selected._id, text, messageId: `message_${crypto.randomUUID().replace(/-/g, "")}` };
    }
    const saved = await mutate(() => threadApi.addNote(selected._id, {
      expected_revision: selected.revision, message_id: noteOperation.current!.messageId, text,
    }));
    if (saved) noteOperation.current = null;
    return saved;
  };
  const recordAcceptance = async (action: "accept" | "shareExample", expectedAcceptedRevision = 0): Promise<boolean> => {
    if (!selected?.current_draft) return false;
    const serial = ++operationSerial.current;
    const context = viewContext.current;
    const draftItemId = selected.current_draft.item_id;
    const draftRevision = selected.current_draft.revision;
    if (acceptanceOperation.current?.action !== action || acceptanceOperation.current.threadId !== selected._id ||
        acceptanceOperation.current.draftItemId !== draftItemId ||
        acceptanceOperation.current.draftRevision !== draftRevision ||
        acceptanceOperation.current.expectedAcceptedRevision !== expectedAcceptedRevision) {
      acceptanceOperation.current = { action, threadId: selected._id, draftItemId, draftRevision, expectedAcceptedRevision,
        operationId: crypto.randomUUID().replace(/-/g, "") };
    }
    setBusy(true);
    setActionError(null);
    try {
      await threadApi[action](selected._id, {
        operation_id: acceptanceOperation.current.operationId,
        draft_item_id: draftItemId,
        draft_revision: draftRevision,
        expected_accepted_revision: expectedAcceptedRevision,
      });
      if (action === "shareExample") {
        if (!isCurrent(serial, context)) return false;
        acceptanceOperation.current = null;
        void events.refresh();
        return true;
      }
      const updated = await threadApi.get(selected._id);
      if (!isCurrent(serial, context)) return false;
      events.adopt(updated);
      list.upsert(updated);
      void events.refresh();
      acceptanceOperation.current = null;
      return true;
    } catch (cause) {
      if (isCurrent(serial, context)) {
        setActionError(threadErrorMessage(cause) ?? t("threads.actionFailed"));
        void events.refresh();
      }
      return false;
    } finally { if (isCurrent(serial, context)) setBusy(false); }
  };

  return <section className={`threads-page app-main ${showMobileList ? "threads-mobile-show-list" : ""}`} aria-label={t("threads.title")}>
    <div className="threads-layout">
      <LinkedRecordsPanel thread={selected} items={selectedItems} busy={busy} onOpenDocument={onOpenDocument} onUpdateDocuments={replaceDocuments} />
      <div className="threads-workspace">
        <div className="threads-workspace-header">
          <AppButton size="sm" className="threads-mobile-list-toggle" aria-expanded={showMobileList}
            aria-controls="threads-inbox-list" onClick={() => setShowMobileList(value => !value)}>{t("threads.listTitle")}</AppButton>
          {filterDocumentId && <AppButton size="sm" onClick={() => setQuery({ thread_document: null })}>{t("threads.showAll")}</AppButton>}
        </div>
        <ThreadBatchPanel key={`${userId ?? ""}:${activeBranch}`} api={api} ownerId={userId} branch={activeBranch} ready={Boolean(capabilities?.annotation_ready)}
          datamodelReady={Boolean(capabilities?.datamodel_generation_ready)}
          datamodelReasons={capabilities?.datamodel_reasons ?? []}
          maxBatchDocuments={capabilities?.max_batch_documents} contextOptions={capabilities?.context_options}
          savedExtractionReady={Boolean(capabilities?.saved_extraction_ready)}
          extractionSource={batchSource?.ownerId === userId ? batchSource : null}
          onOpenThread={select} expanded={params.get("batch") === "1"}
          onExpandedChange={expanded => { if (!expanded) setBatchSource(null); setQuery({ batch: expanded ? "1" : null }); }} />
        {actionError && <p role="alert" className="threads-error">{actionError}</p>}
        {composing && <ThreadComposer key={JSON.stringify([userId, activeBranch,
          initialExtraction?.modelDraft ?? null, initialExtraction ? null : filterDocumentId ?? selectedDocumentId,
          composerEntry.task ?? null, composerEntry.serial])}
          api={api} ownerId={userId} documentId={initialExtraction ? null : filterDocumentId ?? selectedDocumentId}
          initialTask={composerEntry.task}
          initial={initialExtraction ?? undefined}
          onSave={saveIntent} onGenerate={generate} busy={busy} generationReady={Boolean(capabilities?.annotation_ready)}
          contextOptions={capabilities?.context_options} />}
        {!composing && selected && <>
          <ThreadDetail key={`${userId ?? ""}:${selected._id}`} api={api} thread={selected} items={selectedItems} ownerId={selected.owner_id || userId || ""}
            loading={events.loading} busy={busy} error={events.error} conflict={conflict}
            onRetryLoad={() => events.refresh()} onAddMessage={addNote}
            onOpenDocument={onOpenDocument}
            onOpenThread={select}
            onTryExtraction={(documentIds, intent) => {
              if (!selected.current_draft) return;
              operationSerial.current += 1;
              setBusy(false); setGeneratingSaved(false); setActionError(null); setConflict(false);
              pendingCreate.current = null;
              setInitialExtraction({ documentIds, intent, task: "extraction", modelDraft: {
                model_thread_id: selected._id, draft_item_id: selected.current_draft.item_id,
                draft_revision: selected.current_draft.revision,
              } });
              setComposing(true); startComposerEntry();
              setQuery({ thread: null, new_thread: null, new_thread_task: null, batch: null });
            }}
            onOpenExtractionBatch={selected.task === "extraction" && selected.model_draft &&
              selectedItems.some(item => item.type === "user_message") ? () => {
                const intent = [...selectedItems].sort((a, b) => b.sequence - a.sequence)
                  .find(item => item.type === "user_message")?.body.text;
                if (!intent || !selected.model_draft) return;
                setBatchSource({ documentIds: selected.documents.map(document => document.document_id),
                  intent, modelDraft: selected.model_draft, ownerId: userId });
                setComposing(false);
                setComposerEntry(previous => ({ ...previous, task: undefined }));
                setQuery({ batch: "1", new_thread: null, new_thread_task: null });
              } : undefined}
            onEdit={draft => mutate(() => threadApi.edit(selected._id, selected.revision, draft))}
            onAccept={async () => { await recordAcceptance("accept"); }}
            onShareExample={revision => recordAcceptance("shareExample", revision)}
            onRetry={async () => { await mutate(() => threadApi.retry(selected._id, selected.revision)); }}
            onContinueModel={async () => { await mutate(() => threadApi.continueModel(selected._id, selected.revision)); }}
            onPreviewContinuation={() => threadApi.continuationPreview(selected._id)}
            onCompact={async () => {
              if (compactOperation.current?.threadId !== selected._id || compactOperation.current.revision !== selected.revision)
                compactOperation.current = { threadId: selected._id, revision: selected.revision,
                  id: `compact_${crypto.randomUUID().replace(/-/g, "")}` };
              const saved = await mutate(() => threadApi.compact(selected._id, selected.revision, compactOperation.current!.id));
              if (saved) compactOperation.current = null;
            }}
            onContinueNew={async () => {
              if (continuationTarget.current?.threadId !== selected._id || continuationTarget.current.revision !== selected.revision)
                continuationTarget.current = { threadId: selected._id, revision: selected.revision, id: threadId() };
              const id = continuationTarget.current.id;
              if (await createLinkedThread(() => threadApi.continueInNewThread(selected._id, selected.revision, id)))
                continuationTarget.current = null;
            }}
            publicationReady={Boolean(capabilities?.publication_ready)}
            publicationReason={capabilities?.publication_reason}
            onPublicationReadiness={() => threadApi.publicationReadiness(selected._id)}
            onPreparePublication={request => threadApi.preparePublication(selected._id, request)}
            onPublishPublication={request => threadApi.publishPublication(selected._id, request)}
            onReviewModel={async decision => {
              if (!selected.current_draft) return;
              await mutate(() => threadApi.reviewModel(selected._id, {
                expected_revision: selected.revision, draft_item_id: selected.current_draft!.item_id,
                draft_revision: selected.current_draft!.revision, decision,
              }));
            }}
            onEditModel={rdf => {
              const draft = selected.current_draft;
              if (!draft) return Promise.resolve(false);
              return mutate(() => threadApi.saveModelDraft(selected._id, {
                expected_revision: selected.revision, draft_item_id: draft.item_id,
                draft_revision: draft.revision, ...rdf,
              }));
            }}
            onStageReview={async (decision, reason) => {
              const gate = selected.pending_stage_review;
              if (!gate) return false;
              const payload = JSON.stringify([userId, activeBranch, selected._id, selected.revision, gate,
                decision, reason?.trim() ?? ""]);
              if (stageReviewOperation.current?.payload !== payload)
                stageReviewOperation.current = { payload, id: `stage_review_${crypto.randomUUID().replace(/-/g, "")}` };
              const saved = await mutate(() => threadApi.decideStageReview(selected._id, {
                expected_revision: selected.revision, operation_id: stageReviewOperation.current!.id,
                ...gate, decision, ...(reason?.trim() ? { reason: reason.trim() } : {}),
              }));
              if (saved) stageReviewOperation.current = null;
              return saved;
            }}
            onSaveCQ={request => mutate(() => threadApi.saveCQDecision(selected._id, request))}
            onReviewExtraction={async decision => {
              if (!selected.current_draft) return;
              await mutate(async () => (await threadApi.reviewExtraction(selected._id, {
                expected_revision: selected.revision, draft_item_id: selected.current_draft!.item_id,
                draft_revision: selected.current_draft!.revision, decision,
              })).thread);
            }}
            onDiscussExtractionModel={async (evidenceIndex, reason, stillCurrent) => {
              const draft = selected.current_draft;
              if (!draft || selected.task !== "extraction" || !reason.trim()) return;
              const payload = JSON.stringify([userId, selected._id, selected.revision,
                draft.item_id, draft.revision, evidenceIndex, reason.trim()]);
              if (exceptionTarget.current?.payload !== payload)
                exceptionTarget.current = { payload, id: threadId() };
              const id = exceptionTarget.current.id;
              if (await createLinkedThread(() => threadApi.discussExtractionModel(selected._id, {
                  expected_revision: selected.revision, new_thread_id: id,
                  draft_item_id: draft.item_id,
                  draft_revision: draft.revision, evidence_index: evidenceIndex,
                  reason: reason.trim(),
                }), stillCurrent))
                exceptionTarget.current = null;
            }}
            onStatus={async action => { await mutate(() => threadApi.changeStatus(selected._id, action, selected.revision)); }}
            onGenerateSaved={() => setGeneratingSaved(true)}
            generationPanel={(recipe, recipePending, explicitExampleMax) => generatingSaved && (selected.task === "extraction" ? selected.status === "needs_input" :
              ["needs_input", "needs_review", "failed"].includes(selected.status)) &&
              (selected.task === "extraction" ?
              <ExtractionRunPanel key={`${selected._id}:extraction`} api={api} ownerId={userId} thread={selected} items={selectedItems}
                ready={Boolean(capabilities?.extraction_ready)} reasons={capabilities?.extraction_reasons ?? []}
                savedReady={Boolean(capabilities?.saved_extraction_ready)} savedReasons={capabilities?.saved_extraction_reasons ?? []}
                busy={busy} onRun={extract} /> : selected.task === "datamodel" ?
              <ModelGenerationPanel key={`${selected._id}:datamodel`} api={api} ownerId={userId} thread={selected} items={selectedItems}
                ready={Boolean(capabilities?.datamodel_generation_ready)} reasons={capabilities?.datamodel_reasons ?? []}
                busy={busy} workflow={{ recipe, pending: recipePending, explicitExampleMax }} contextOptions={capabilities?.context_options}
                onRun={generateModel} /> :
              <ThreadComposer key={`${selected._id}:annotation`} api={api} ownerId={userId} documentId={null} savedThread={selected} onSave={saveIntent}
                onGenerate={generate} busy={busy} workflow={{ recipe, pending: recipePending, explicitExampleMax }}
                generationReady={Boolean(capabilities?.annotation_ready)} contextOptions={capabilities?.context_options} />)} />
        </>}
        {!composing && !selected && <div className="threads-welcome"><p>{t("threads.chooseThread")}</p>
          <AppButton variant="primary" onClick={begin}>{t("threads.newThread")}</AppButton></div>}
      </div>
      <div id="threads-inbox-list" className={`threads-list-slot ${showMobileList ? "threads-list-slot-open" : ""}`}>
        <ThreadList threads={list.threads} activeId={selectedId} documentId={filterDocumentId}
          loading={list.loading} loadingMore={list.loadingMore} hasMore={list.hasMore} error={list.error}
          query={list.queryInput} onQueryChange={list.setQueryInput}
          onSelect={select} onNew={begin} onRetry={() => void list.reload()} onLoadMore={() => void list.loadMore()} />
      </div>
    </div>
  </section>;
}
