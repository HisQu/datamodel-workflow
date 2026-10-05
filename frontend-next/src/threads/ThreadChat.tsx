import { internalLinkProps } from "../ui/internalLink";
import type { InternalLinkEvent } from "../ui/internalLink";
import { useState } from "react";
import { useAuth } from "../auth";
import AppButton from "../ui/AppButton";
import type { ArtifactRef, DocumentRef, OntologyPin, Reference, ThreadItem } from "./threadTypes";
import { inputResult } from "./threadTypes";
import { useThreadChat } from "./useThreadChat";
import PendingHumanInput from "./PendingHumanInput";
import ThreadContinuation from "./ThreadContinuation";
import ThreadRunControls from "./ThreadRunControls";
import HistoricalRecording, { RecordedResults } from "./RecordedResults";
import ReferenceChip from "./ReferenceChip";
import "./threadChat.css";
import ExactResultView from "./ExactResultView";
import ThreadPublicationWorkflow from "./ThreadPublicationWorkflow";
import ThreadModelComparison from "./ThreadModelComparison";
import type { ExtractionRelease, ReleasePreparation } from "../publication";
import { sameResultReference } from "./exactResult";

function HistoryItem({ item, ownerId, accountId, onOpenReference, onOpenOntology }: {
  item: ThreadItem; ownerId: string; accountId: string; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void;
  onOpenOntology?: (pin: OntologyPin, event?: InternalLinkEvent) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const actor = item.type === "recorded_event" ? item.body.actor_id : item.type === "user_message" ? ownerId : null;
  return <article className="thread-history-item">
    <header><strong>{actor ?? item.type.replaceAll("_", " ")}</strong>{item.created_at && <time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time>}</header>
    {item.type === "user_message" ? <p className="thread-message-text">{item.body.text}</p> : item.type === "recorded_event" ? <>
      {item.body.event.type === "created" ? <><p className="thread-message-text">{item.body.event.intent}</p>{item.body.event.documents.map(reference => <ReferenceChip key={`${reference.document_id}-${reference.revision}`} reference={reference} onOpen={onOpenReference} />)}</>
        : item.body.event.type === "human" ? <p>{item.body.event.input.reason}</p>
          : item.body.event.type === "human_inputs" ? item.body.event.inputs.map(input => <p key={input.step_id}><strong>{input.actor_id}</strong> · {input.step_id}: {input.reason}</p>)
          : <p>{item.body.event.type.replaceAll("_", " ")}</p>}
      <details><summary>Recorded event</summary><pre>{JSON.stringify(item.body.event, null, 2)}</pre></details>
    </> : item.type === "run_recording" ? <details onToggle={event => setExpanded(event.currentTarget.open)}>
      <summary>Recorded run {item.body.run_id}{item.body.ordinal === undefined || item.body.ordinal === null ? "" : ` · checkpoint ${item.body.ordinal}`}</summary>
      {expanded && <HistoricalRecording threadId={item.thread_id} accountId={accountId} runId={item.body.run_id} ordinal={item.body.ordinal} onOpenReference={onOpenReference} onOpenOntology={onOpenOntology} />}
    </details> : <details><summary>{item.type === "accepted" ? "Accepted evidence" : item.type === "draft" ? "Recorded draft" : "Recorded details"}</summary><pre>{JSON.stringify(item.body, null, 2)}</pre></details>}
  </article>;
}

export interface ThreadChatProps {
  threadId: string; onOpenReference: (reference: ArtifactRef | DocumentRef, event?: InternalLinkEvent) => void;
  onOpenPipeline: (threadId: string, runId?: string, event?: InternalLinkEvent) => void; onDecision?: () => void; onOpenThread?: (threadId: string) => void;
  resultReference?: ArtifactRef;
  onOpenOntology?: (pin: OntologyPin, event?: InternalLinkEvent) => void;
  onReuseResult?: (reference: ArtifactRef) => void;
  onCandidateReady?: (candidate: ReleasePreparation) => void;
  onReleased?: (release: ExtractionRelease) => void;
}

export default function ThreadChat(props: ThreadChatProps) {
  const { account } = useAuth();
  if (!account) return <p>Sign in to view this thread.</p>;
  if (props.resultReference) return <ExactResultView key={JSON.stringify(props.resultReference)} reference={props.resultReference} accountId={account.id} onOpenReference={props.onOpenReference} onOpenPipeline={props.onOpenPipeline} onOpenOntology={props.onOpenOntology} onReuseResult={props.onReuseResult} />;
  return <LiveThreadChat {...props} />;
}

function LiveThreadChat({ threadId, onOpenReference, onOpenPipeline, onDecision, onOpenThread, onCandidateReady, onReleased, onOpenOntology, onReuseResult }: ThreadChatProps) {
  const { account } = useAuth();
  const state = useThreadChat(threadId, account?.id);
  if (!account) return <p>Sign in to view this thread.</p>;
  if (state.thread.isPending) return <p>Loading thread…</p>;
  if (state.thread.error) return <p role="alert">{state.thread.error.message}</p>;
  const thread = state.thread.data;
  const pendingId = state.nodes.data?.pending_step_id;
  const pending = state.nodes.data?.nodes.find(node => node.id === pendingId && node.status === "needs_input" && node.mode === "human");
  const preparedStep = state.recording.data?.prepared.steps.find(step => step.id === pending?.id);
  const step = state.steps.data?.find(candidate => candidate.kind === preparedStep?.kind);
  const target = pending ? inputResult(state.recording.data, pending.id, "target") : undefined;
  const frozenContext = state.recording.data?.prepared.context_reference;
  const targetUsesSource = !!target && (target.reference.origin?.attempt_id === thread.prepared?.run_id
    || !!frozenContext && sameResultReference(target.reference, frozenContext));
  const targetSource = targetUsesSource && state.recording.data?.prepared.documents.length === 1 ? state.recording.data.prepared.documents[0] : undefined;
  const items = state.events.data?.pages.flatMap(page => page.items) ?? [];
  const uniqueItems = [...new Map(items.map(item => [item.item_id, item])).values()];
  const outcome = thread.status === "complete" ? thread.terminal_outcome ?? "completed" : thread.status;
  return <section className="thread-chat" aria-label="Thread conversation">
    <header className="thread-chat-heading"><div><h2>{thread.intent || thread.thread_id}</h2><p>{outcome.replaceAll("_", " ")} · revision {thread.revision}</p></div>
      <AppButton {...internalLinkProps(event => event ? onOpenPipeline(threadId, undefined, event) : onOpenPipeline(threadId))}>Open pipeline</AppButton></header>
    {state.nodes.data && <section aria-label="Run progress" className="thread-run-strip"><ol>{state.nodes.data.nodes.map(node => <li key={node.id}>
      <strong>{node.id}</strong> <span>{node.status.replaceAll("_", " ")}</span>{node.reason && <p>{node.reason}</p>}
      {node.output && <ReferenceChip reference={node.output} onOpen={onOpenReference} />}
    </li>)}</ol></section>}
    <section aria-label="Event history">
      {uniqueItems.map(item => <HistoryItem key={item.item_id} item={item} accountId={account.id} ownerId={thread.owner_id} onOpenReference={onOpenReference} onOpenOntology={onOpenOntology} />)}
      {state.events.isPending && <p>Loading event history…</p>}
      {state.events.error && <p role="alert">{state.events.error.message}</p>}
      {state.events.hasNextPage && <AppButton disabled={state.events.isFetchingNextPage} onClick={() => void state.events.fetchNextPage()}>Load more recorded events</AppButton>}
    </section>
    {state.recording.data && <section aria-label="Current run results"><h3>Current run</h3><RecordedResults recording={state.recording.data} onOpenReference={onOpenReference} onOpenOntology={onOpenOntology} onReuseResult={onReuseResult} thread={thread} onSaved={state.refresh} onOpenThread={onOpenThread} /></section>}
    {state.recording.data && <ThreadPublicationWorkflow key={`publication-${JSON.stringify([account.id, threadId, state.recording.data.prepared.run_id])}`} thread={thread} recording={state.recording.data} accountId={account.id}
      onOpenReference={onOpenReference} onCandidateReady={onCandidateReady} onReleased={onReleased} />}
    {state.recording.data && <ThreadModelComparison key={`comparison-${JSON.stringify([account.id, threadId, state.recording.data.prepared.run_id])}`}
      thread={thread} recording={state.recording.data} accountId={account.id} onOpenReference={onOpenReference} onOpenOntology={onOpenOntology} />}
    {pending && step && <PendingHumanInput key={`${thread.prepared?.run_id}-${pending.id}`} thread={thread} node={pending} step={step} accountId={account.id} target={target} source={targetSource}
      onOpenOntology={onOpenOntology}
      onRefresh={state.refresh} onSaved={async () => { await state.refresh(); onDecision?.(); }} />}
    {thread.status === "paused" && !pending && <p>{state.nodes.data?.reason ?? "This run is paused. Open the pipeline for its recorded state."}</p>}
    {[state.nodes.error, state.recording.error, state.steps.error].filter(Boolean).map((error, index) => <p role="alert" key={index}>{error?.message}</p>)}
    <ThreadRunControls key={`run-${threadId}`} thread={thread} nodes={state.nodes.data} onSaved={state.refresh} onOpenPipeline={onOpenPipeline} />
    <ThreadContinuation key={`continue-${threadId}`} thread={thread} accountId={account.id} onSaved={state.refresh} onOpenReference={onOpenReference} onOpenThread={onOpenThread} />
  </section>;
}
