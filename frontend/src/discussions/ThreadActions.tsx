import React, { useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import AppButton from "../components/ui/AppButton";
import { requireData, requireOwner } from "./contracts";
import type { DocumentTarget, Run } from "./contracts";
import { useActiveScope } from "./useActiveScope";

/** Commands retain server continuation semantics; preparation remains in the pipeline view. */
export default function ThreadActions({ run, ownerId, onSaved, onSelectThread, onOpenPipeline, onOpenDocument }: {
  run: Run; ownerId: string; onSaved: () => Promise<void>; onSelectThread: (id: string) => void;
  onOpenPipeline: (id: string) => void; onOpenDocument: (document: DocumentTarget) => void;
}) {
  const client = useBackendClient();
  const active = useActiveScope();
  const [inspect, setInspect] = useState(false);
  const compactId = useRef(crypto.randomUUID());
  const nextId = useRef(crypto.randomUUID());
  const running = ["queued", "running", "paused"].includes(run.status);
  const params = { path: { thread_id: run.thread_id } };
  const preview = useQuery({ queryKey: ["discussions", ownerId, "thread", run.branch, run.thread_id, "continuation", run.revision],
    enabled: inspect && !running,
    queryFn: async ({ signal }) => requireData(await client.GET("/api/threads/{thread_id}/continuation-preview", { params, signal })),
  });
  const continuation = useMutation({
    mutationFn: async (mode: "same" | "compact" | "new") => {
      if (!active.current || running || !preview.data) throw new Error("Load the continuation preview first.");
      const revision = { expected_revision: run.revision };
      const result = mode === "new" ? await client.POST("/api/threads/{thread_id}/continue-in-new-thread", {
        params, body: { ...revision, new_thread_id: nextId.current },
      }) : mode === "compact" ? await client.POST("/api/threads/{thread_id}/compact", {
        params, body: { ...revision, operation_id: compactId.current },
      }) : await client.POST("/api/threads/{thread_id}/continue", { params, body: revision });
      const value = requireOwner(requireData(result), ownerId);
      if (value._id !== (mode === "new" ? nextId.current : run.thread_id) || value.branch !== run.branch) throw new Error("The continuation does not match this thread.");
      return value;
    },
    onSuccess: (value, mode) => {
      if (!active.current) return;
      if (mode === "new") onSelectThread(value._id);
      onOpenPipeline(value._id);
      void onSaved();
    },
    onError: () => { if (active.current) void onSaved(); },
  });
  const control = useMutation({
    mutationFn: async (action: "cancel" | "retry") => {
      if (!active.current) throw new Error("The selected thread changed.");
      const revision = { expected_revision: run.revision };
      if (action === "cancel") return requireOwner(requireData(await client.POST("/api/runs/{thread_id}/cancel", {
        params, body: { ...revision, reason: "Owner cancelled this run" },
      })), ownerId);
      return requireOwner(requireData(await client.POST("/api/threads/{thread_id}/retry", { params, body: revision })), ownerId);
    },
    onSuccess: () => { if (active.current) return onSaved(); },
    onError: () => { if (active.current) void onSaved(); },
  });
  const busy = control.isPending || continuation.isPending;
  return <section aria-label="Thread actions" className="discussion-form">
    {running ? <div><AppButton size="sm" variant="danger" disabled={busy} onClick={() => control.mutate("cancel")}>Cancel run</AppButton></div>
      : <details onToggle={event => setInspect(event.currentTarget.open)}><summary>Continue with recorded state</summary>
        {preview.isPending && inspect && <p role="status">Loading continuation…</p>}
        {preview.data && <>
          <p>{preview.data.original_intent.text}</p>
          {preview.data.pending_notes.map(note => <p key={note.item_id}>{note.text}</p>)}
          <div className="discussion-actions">{preview.data.source_refs.map(source => <AppButton key={`${source.document_id}-${source.revision}`}
            size="xs" onClick={() => onOpenDocument(source)}>{source.document_id}</AppButton>)}</div>
          {preview.data.unresolved.length > 0 && <ul>{preview.data.unresolved.map((issue, index) => <li key={index}>{issue}</li>)}</ul>}
          <details><summary>Carried state</summary><pre>{JSON.stringify(preview.data, null, 2)}</pre></details>
        </>}
        <div className="discussion-actions"><AppButton size="sm" disabled={busy || !preview.data} onClick={() => continuation.mutate("same")}>Continue in this thread</AppButton>
          <AppButton size="sm" disabled={busy || !preview.data} onClick={() => continuation.mutate("compact")}>Compact and continue</AppButton>
          <AppButton size="sm" disabled={busy || !preview.data} onClick={() => continuation.mutate("new")}>Continue in a new thread</AppButton></div>
      </details>}
    {run.status === "failed" && run.prepared && <div><AppButton size="sm" disabled={busy} onClick={() => control.mutate("retry")}>Retry frozen run</AppButton></div>}
    {(control.error || continuation.error || preview.error) && <p role="alert">{(control.error ?? continuation.error ?? preview.error)?.message}</p>}
  </section>;
}
