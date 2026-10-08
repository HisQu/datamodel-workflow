import React from "react";
import AppButton from "../components/ui/AppButton";
import { exactCheckpoint } from "./contracts";
import type { DocumentTarget, Reference, Recording, Run } from "./contracts";
import AnnotationResult, { annotationDraft } from "./AnnotationResult";
import SendToDesign from "./SendToDesign";

export default function RecordedResults({ recording, ordinal, onOpenDocument, onOpenResult, run, ownerId, onSaved, onSelectThread, onOpenPipeline }: {
  recording: Recording; ordinal?: number; onOpenDocument: (document: DocumentTarget) => void; onOpenResult?: (reference: Reference) => void;
  run?: Run; ownerId?: string; onSaved?: () => Promise<void>; onSelectThread?: (id: string) => void; onOpenPipeline?: (id: string) => void;
}) {
  return <>{recording.checkpoints.filter(item => ordinal === undefined || item.ordinal === ordinal).map(checkpoint => {
    let error: string | undefined;
    if (checkpoint.result) {
      try {
        const exact = exactCheckpoint(recording, checkpoint.result.reference);
        if (exact.run_id !== checkpoint.run_id || exact.ordinal !== checkpoint.ordinal) throw new Error("The result does not match this checkpoint.");
      } catch (cause) { error = cause instanceof Error ? cause.message : "Result unavailable."; }
    }
    const source = recording.prepared.documents.length === 1 ? recording.prepared.documents[0] : undefined;
    const draft = checkpoint.result?.reference.kind === "annotations" ? annotationDraft(checkpoint.result.payload) : undefined;
    return <article className="discussion-checkpoint" key={`${checkpoint.run_id}-${checkpoint.ordinal}`}>
      <header><strong>{checkpoint.step_id}</strong><time dateTime={checkpoint.created_at}>{new Date(checkpoint.created_at).toLocaleString()}</time></header>
      {checkpoint.action && <p>{checkpoint.action.reason}</p>}
      {checkpoint.transcript.map((message, index) => <section key={index} aria-label={`Recorded ${message.role} message`}>
        <strong>{message.role}</strong>{message.content && <p>{message.content}</p>}
      </section>)}
      {error ? <p role="alert">{error}</p> : checkpoint.result ? <>
        {draft && source && <AnnotationResult draft={draft} source={source} />}
        <details><summary>{checkpoint.result.reference.kind} result</summary>
          <p className="app-text-muted">{checkpoint.result.reference.producer_id} · {checkpoint.result.reference.sha256}</p>
          <pre>{JSON.stringify(checkpoint.result.payload, null, 2)}</pre>
        </details>
        {onOpenResult && <AppButton size="xs" onClick={() => onOpenResult(checkpoint.result!.reference)}>Open result</AppButton>}
      </> : <p className="app-text-muted">No result recorded.</p>}
      {source && <AppButton size="xs" onClick={() => onOpenDocument(source.document)}>Open document</AppButton>}
      {checkpoint.report.issues?.map((issue, index) => <p key={index}>{issue.message}</p>)}
      {run && ownerId && onSaved && onSelectThread && onOpenPipeline && <SendToDesign run={run} recording={recording}
        checkpoint={checkpoint} ownerId={ownerId} onSaved={onSaved} onSelectThread={onSelectThread} onOpenPipeline={onOpenPipeline} />}
    </article>;
  })}</>;
}
