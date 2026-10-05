import type { InternalLinkEvent } from "../ui/internalLink";
import { useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import AppButton from "../ui/AppButton";
import type { Reference, Thread } from "./threadTypes";
import ReferenceChip from "./ReferenceChip";

export default function ThreadContinuation({ thread, accountId, onSaved, onOpenReference, onOpenThread }: {
  thread: Thread; accountId: string; onSaved: () => Promise<void>; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void; onOpenThread?: (threadId: string) => void;
}) {
  const [note, setNote] = useState("");
  const [inspect, setInspect] = useState(false);
  const messageId = useRef(crypto.randomUUID());
  const compactId = useRef(crypto.randomUUID());
  const nextThreadId = useRef(crypto.randomUUID());
  const [createdThread, setCreatedThread] = useState<string | null>(null);
  const preview = useQuery({
    queryKey: ["thread-chat", accountId, thread.thread_id, "continuation", thread.revision], enabled: inspect,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/threads/{thread_id}/continuation-preview", { params: { path: { thread_id: thread.thread_id } }, signal })),
  });
  const save = useMutation({
    mutationFn: async () => requireData(await api.POST("/api/threads/{thread_id}/messages", { params: { path: { thread_id: thread.thread_id } }, body: { expected_revision: thread.revision, message_id: messageId.current, text: note.trim() } })),
    onSuccess: async () => { setNote(""); messageId.current = crypto.randomUUID(); await onSaved(); },
    onError: onSaved,
  });
  const continuation = useMutation({
    mutationFn: async (mode: "same" | "compact" | "new") => {
      const params = { path: { thread_id: thread.thread_id } };
      if (mode === "new") return requireData(await api.POST("/api/threads/{thread_id}/continue-in-new-thread", { params, body: { expected_revision: thread.revision, new_thread_id: nextThreadId.current } }));
      if (mode === "compact") return requireData(await api.POST("/api/threads/{thread_id}/compact", { params, body: { expected_revision: thread.revision, operation_id: compactId.current } }));
      return requireData(await api.POST("/api/threads/{thread_id}/continue", { params, body: { expected_revision: thread.revision } }));
    },
    onSuccess: async (result, mode) => {
      if (mode === "new") { setCreatedThread(result._id); nextThreadId.current = crypto.randomUUID(); }
      compactId.current = crypto.randomUUID(); await onSaved();
    },
    onError: onSaved,
  });
  const busy = save.isPending || continuation.isPending;
  const inactive = !["queued", "running", "paused"].includes(thread.status);
  return <section className="thread-continuation" aria-label="Notes and continuation">
    <form onSubmit={event => { event.preventDefault(); if (note.trim() && !busy) save.mutate(); }}>
      <label>Note for this thread<textarea value={note} onChange={event => { setNote(event.target.value); messageId.current = crypto.randomUUID(); }} disabled={busy} /></label>
      <p>Notes are saved for the next continuation. A note does not start a model run.</p>
      <AppButton type="submit" disabled={busy || !note.trim()}>Save note</AppButton>
    </form>
    {inactive && <details onToggle={event => setInspect(event.currentTarget.open)}><summary>Continue with recorded state</summary>
      <p>Continue carries recorded results, decisions and unresolved issues. Preview and run the pipeline to make another attempt.</p>
      {preview.isPending && inspect && <p>Loading carried state…</p>}
      {preview.data && <>
        <p>{preview.data.original_intent.text}</p>
        {preview.data.pending_notes.map(message => <p key={message.item_id}>{message.text}</p>)}
        {preview.data.source_refs.map(reference => <ReferenceChip key={`${reference.document_id}-${reference.revision}`} reference={reference} onOpen={onOpenReference} />)}
        {preview.data.unresolved.length > 0 && <ul>{preview.data.unresolved.map((issue, index) => <li key={index}>{issue}</li>)}</ul>}
        <details><summary>Continuation preview details</summary><pre>{JSON.stringify(preview.data, null, 2)}</pre></details>
      </>}
      <div className="thread-actions"><AppButton disabled={busy || !preview.data} onClick={() => continuation.mutate("same")}>Continue in this thread</AppButton>
        <AppButton disabled={busy || !preview.data} onClick={() => continuation.mutate("compact")}>Compact and continue</AppButton>
        <AppButton disabled={busy || !preview.data} onClick={() => continuation.mutate("new")}>Continue in a new thread</AppButton></div>
    </details>}
    {createdThread && <p>Created continuation thread {createdThread}. {onOpenThread && <AppButton onClick={() => onOpenThread(createdThread)}>Open continuation thread</AppButton>}</p>}
    {(save.error || continuation.error || preview.error) && <p role="alert">{(save.error ?? continuation.error ?? preview.error)?.message}</p>}
  </section>;
}
