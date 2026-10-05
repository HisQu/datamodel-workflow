import type { InternalLinkEvent } from "../ui/internalLink";
import { useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import type { ArtifactRef, OntologyPin, RecordedRun, Reference, Thread } from "./threadTypes";
import AppButton from "../ui/AppButton";
import ResultView from "./ResultView";
import SendToDesign from "./SendToDesign";
import { annotationClassLinks } from "./annotationClassLinks";

export function RecordedResults({ recording, ordinal, onOpenReference, thread, onSaved, onOpenThread, onOpenOntology, onReuseResult }: {
  recording: RecordedRun; ordinal?: number; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void;
  thread?: Thread; onSaved?: () => Promise<void>; onOpenThread?: (id: string) => void;
  onOpenOntology?: (pin: OntologyPin, event?: InternalLinkEvent) => void;
  onReuseResult?: (reference: ArtifactRef) => void;
}) {
  const checkpoints = recording.checkpoints.filter(checkpoint => ordinal === undefined || checkpoint.ordinal === ordinal);
  return <>{checkpoints.map(checkpoint => <article key={`${checkpoint.run_id}-${checkpoint.ordinal}`} className="thread-checkpoint">
    <header><strong>{checkpoint.step_id}</strong> · {checkpoint.actor_id} ({checkpoint.actor_mode}) <time dateTime={checkpoint.created_at}>{new Date(checkpoint.created_at).toLocaleString()}</time></header>
    {checkpoint.action && <p>{checkpoint.action.reason}</p>}
    {checkpoint.transcript.length > 0 && <details><summary>Recorded conversation ({checkpoint.transcript.length} messages)</summary>
      {checkpoint.transcript.map((message, index) => <section key={index} aria-label={`Recorded ${message.role} message`}>
        <strong>{message.role}</strong>{message.content && <p className="thread-message-text">{message.content}</p>}
        <details><summary>Message details</summary><pre>{JSON.stringify(message, null, 2)}</pre></details>
      </section>)}
    </details>}
    {checkpoint.result ? <ResultView result={checkpoint.result} source={recording.prepared.documents.length === 1 ? recording.prepared.documents[0] : undefined} onOpenReference={onOpenReference} onOpenOntology={onOpenOntology} {...annotationClassLinks(recording, checkpoint)} /> : <p>No result was produced. {checkpoint.report.issues?.map(issue => issue.message).join(" ")}</p>}
    {checkpoint.result && onReuseResult && <AppButton onClick={() => onReuseResult(checkpoint.result!.reference)}>Use as pipeline input</AppButton>}
    {checkpoint.turns.length > 0 && <details><summary>Recorded model turns</summary><pre>{JSON.stringify(checkpoint.turns, null, 2)}</pre></details>}
    {thread && onSaved && <SendToDesign thread={thread} recording={recording} checkpoint={checkpoint} onSaved={onSaved} onOpenThread={onOpenThread} onOpenReference={onOpenReference} />}
  </article>)}</>;
}

export default function HistoricalRecording({ threadId, runId, ordinal, accountId, onOpenReference, onOpenOntology }: {
  threadId: string; runId: string; ordinal?: number | null; accountId: string; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void;
  onOpenOntology?: (pin: OntologyPin, event?: InternalLinkEvent) => void;
}) {
  const recording = useQuery({
    queryKey: ["thread-chat", accountId, threadId, "history", runId],
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}/recording", { params: { path: { thread_id: threadId }, query: { run_id: runId } }, signal })),
  });
  if (recording.isPending) return <p>Loading recorded run…</p>;
  if (recording.error) return <p role="alert">{recording.error.message}</p>;
  return <RecordedResults recording={recording.data} ordinal={ordinal ?? undefined} onOpenReference={onOpenReference} onOpenOntology={onOpenOntology} />;
}
