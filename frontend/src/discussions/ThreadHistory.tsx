import React, { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import AppButton from "../components/ui/AppButton";
import ThreadStatusBadge from "../components/threads/ThreadStatusBadge";
import { requireData, requireOwner, inputResult } from "./contracts";
import type { DocumentTarget, Reference, Schema, ThreadItem } from "./contracts";
import ThreadPublicationWorkflow from "../publication/ThreadPublicationWorkflow";
import { useDiscussion } from "./useDiscussionData";
import { useActiveScope } from "./useActiveScope";
import RecordedResults from "./RecordedResults";
import HumanInput from "./HumanInput";
import ThreadActions from "./ThreadActions";

export default function ThreadHistory({ ownerId, threadId, branch, onOpenDocument, onOpenPipeline, onSelectThread, onOpenResult, onRead, onCandidateReady, onReleased }: {
  ownerId: string; threadId: string; branch: string; onOpenDocument: (document: DocumentTarget) => void;
  onOpenPipeline: (id: string) => void; onRead: (projectId: string, revision: number) => void;
  onSelectThread: (id: string) => void;
  onOpenResult?: (reference: Reference) => void;
  onCandidateReady?: (candidate: Schema["ReleasePreparationView"]) => void;
  onReleased?: (release: Schema["ExtractionReleaseView"]) => void;
}) {
  const state = useDiscussion(ownerId, threadId, branch);
  const run = state.run.data;
  const pages = state.events.data?.pages;
  const thread = pages?.[pages.length - 1]?.thread;
  useEffect(() => { if (thread) onRead(thread.project_id, thread.revision); }, [thread, onRead]);
  if (state.run.isPending) return <p role="status">Loading thread…</p>;
  if (state.run.error || !run) return <p role="alert">{state.run.error?.message ?? "Thread unavailable."}
    <AppButton size="sm" onClick={() => void state.refresh()}>Retry</AppButton></p>;
  const items = Array.from(new Map((pages?.flatMap(page => page.items) ?? []).map(item => [item.item_id, item])).values())
    .sort((a, b) => a.sequence - b.sequence);
  const recording = state.recording.data;
  const pending = state.nodes.data?.nodes.find(node => node.id === state.nodes.data?.pending_step_id
    && node.status === "needs_input" && node.mode === "human");
  const preparedStep = recording?.prepared.steps.find(step => step.id === pending?.id);
  const step = state.steps.data?.find(spec => spec.kind === preparedStep?.kind);
  const target = pending && recording ? inputResult(recording, pending.id, "target") : undefined;
  return <section aria-label="Thread history">
    <header className="discussion-heading"><h2 className="app-section-title">{thread?.name || run.intent || "Thread"}</h2>
      {thread && <ThreadStatusBadge status={thread.status} task={thread.task} />}
      <AppButton size="sm" onClick={() => onOpenPipeline(threadId)}>Open pipeline</AppButton>
      <AppButton size="sm" onClick={() => void state.refresh()}>Refresh</AppButton></header>
    <div className="discussion-actions">{run.documents?.map(document => <AppButton key={`${document.document_id}-${document.revision}`}
      size="xs" onClick={() => onOpenDocument(document)}>{document.document_id}</AppButton>)}</div>
    {state.nodes.data && <ol className="discussion-run-nodes" aria-label="Run steps">{state.nodes.data.nodes.map(node => <li key={node.id}>
      <strong>{node.id}</strong> · {node.status.replace(/_/g, " ")}{node.reason && <p>{node.reason}</p>}
    </li>)}</ol>}
    <div className="discussion-history" aria-label="Message history">{items.map(item => <HistoryItem key={item.item_id}
      item={item} ownerId={ownerId} branch={branch} onOpenDocument={onOpenDocument} onOpenResult={onOpenResult} />)}</div>
    {state.events.isPending && <p role="status">Loading history…</p>}
    {state.events.hasNextPage && <AppButton size="sm" disabled={state.events.isFetchingNextPage}
      onClick={() => void state.events.fetchNextPage()}>More history</AppButton>}
    {recording && <details open><summary>Current run</summary><RecordedResults recording={recording} onOpenDocument={onOpenDocument}
      run={run} ownerId={ownerId} onSaved={state.refresh} onSelectThread={onSelectThread} onOpenPipeline={onOpenPipeline} onOpenResult={onOpenResult} /></details>}
    {recording && onOpenResult && onCandidateReady && onReleased && <ThreadPublicationWorkflow run={run}
      recording={recording} ownerId={ownerId} branch={branch} onCandidateReady={onCandidateReady}
      onReleased={onReleased} onOpenResult={onOpenResult} onOpenThread={onSelectThread} onSaved={state.refresh} />}
    {pending && step && recording && <HumanInput key={JSON.stringify([ownerId, threadId, run.revision, recording.prepared.run_id, pending.id, target?.reference])}
      ownerId={ownerId} run={run} node={pending} step={step} target={target} recording={recording} onSaved={state.refresh} />}
    {run.status === "paused" && (!pending || !step || !recording) && <p className="app-text-muted">Open the pipeline to review the paused step.</p>}
    {run.status === "draft" && <AppButton size="sm" variant="primary" onClick={() => onOpenPipeline(threadId)}>Configure and run</AppButton>}
    {[state.events.error, state.nodes.error, state.recording.error, state.steps.error].map((error, index) => error && <p role="alert" key={index}>{error.message}</p>)}
    <MessageComposer key={`${ownerId}-${threadId}`} ownerId={ownerId} threadId={threadId} revision={run.revision} onSaved={state.refresh} />
    <ThreadActions key={JSON.stringify([ownerId, threadId, run.revision])} run={run} ownerId={ownerId}
      onSaved={state.refresh} onSelectThread={onSelectThread} onOpenPipeline={onOpenPipeline} onOpenDocument={onOpenDocument} />
  </section>;
}

function HistoryItem({ item, ownerId, branch, onOpenDocument, onOpenResult }: {
  item: ThreadItem; ownerId: string; branch: string; onOpenDocument: (document: DocumentTarget) => void; onOpenResult?: (reference: Reference) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const event = item.type === "recorded_event" ? item.body.event : undefined;
  return <article>
    <header><strong>{item.type === "user_message" ? "You" : item.type.replace(/_/g, " ")}</strong>
      {item.created_at && <time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time>}</header>
    {item.type === "user_message" ? <p>{item.body.text}</p> : event?.type === "created" ? <>
      <p>{event.intent}</p><div className="discussion-actions">{event.documents.map(document => <AppButton size="xs"
        key={`${document.document_id}-${document.revision}`} onClick={() => onOpenDocument(document)}>{document.document_id}</AppButton>)}</div>
    </> : event?.type === "human" ? <p>{event.input.step_id}: {event.input.reason}</p>
      : event?.type === "human_inputs" ? event.inputs.map(input => <p key={input.step_id}>{input.step_id}: {input.reason}</p>)
        : event?.type === "status" ? <p>{event.status}{event.reason && ` · ${event.reason}`}</p>
          : item.type === "run_recording" ? <details onToggle={event => setExpanded(event.currentTarget.open)}>
            <summary>Recorded run {item.body.run_id}{item.body.ordinal != null ? ` · ${item.body.ordinal}` : ""}</summary>
            {expanded && <HistoricalRecording ownerId={ownerId} branch={branch} threadId={item.thread_id} runId={item.body.run_id}
              ordinal={item.body.ordinal ?? undefined} onOpenDocument={onOpenDocument} onOpenResult={onOpenResult} />}
          </details> : <details><summary>Details</summary><pre>{JSON.stringify(item.body, null, 2)}</pre></details>}
  </article>;
}

function HistoricalRecording({ ownerId, branch, threadId, runId, ordinal, onOpenDocument, onOpenResult }: {
  ownerId: string; branch: string; threadId: string; runId: string; ordinal?: number; onOpenDocument: (document: DocumentTarget) => void; onOpenResult?: (reference: Reference) => void;
}) {
  const client = useBackendClient();
  const recording = useQuery({ queryKey: ["discussions", ownerId, "thread", branch, threadId, "history", runId],
    queryFn: async ({ signal }) => {
      const data = requireData(await client.GET("/api/runs/{thread_id}/recording", {
        params: { path: { thread_id: threadId }, query: { run_id: runId } }, signal,
      }));
      requireOwner(data.prepared.scope, ownerId);
      if (data.prepared.run_id !== runId) throw new Error("The recording does not match this run.");
      return data;
    },
  });
  if (recording.error) return <p role="alert">{recording.error.message}</p>;
  if (!recording.data) return <p role="status">Loading recording…</p>;
  return <RecordedResults recording={recording.data} ordinal={ordinal} onOpenDocument={onOpenDocument} onOpenResult={onOpenResult} />;
}

function MessageComposer({ ownerId, threadId, revision, onSaved }: {
  ownerId: string; threadId: string; revision: number; onSaved: () => Promise<void>;
}) {
  const client = useBackendClient();
  const active = useActiveScope();
  const [text, setText] = useState("");
  const [messageId, setMessageId] = useState(() => crypto.randomUUID());
  const send = useMutation({
    mutationFn: async () => {
      const data = requireData(await client.POST("/api/threads/{thread_id}/messages", {
        params: { path: { thread_id: threadId } }, body: { expected_revision: revision, message_id: messageId, text: text.trim() },
      }));
      return requireOwner(data, ownerId);
    },
    onSuccess: async () => { if (active.current) { setText(""); setMessageId(crypto.randomUUID()); await onSaved(); } },
    onError: () => { if (active.current) void onSaved(); },
  });
  return <form className="discussion-form" aria-label="Add message" onSubmit={event => {
    event.preventDefault(); if (text.trim() && !send.isPending) send.mutate();
  }}>
    <label className="app-label">Message<textarea className="app-input w-full" rows={2} value={text} disabled={send.isPending}
      onChange={event => { setText(event.target.value); setMessageId(crypto.randomUUID()); }} /></label>
    <div><AppButton type="submit" size="sm" disabled={!text.trim() || send.isPending}>Send message</AppButton></div>
    {send.error && <p role="alert">{send.error.message}</p>}
  </form>;
}
