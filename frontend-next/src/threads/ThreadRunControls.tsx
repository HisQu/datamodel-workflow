import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import AppButton from "../ui/AppButton";
import type { Thread, RunNodes, RecordedRun, PreparedRun, RunRecipe } from "./threadTypes";

export default function ThreadRunControls({ thread, recording, nodes, onSaved }: {
  thread: Thread; recording?: RecordedRun; nodes?: RunNodes; onSaved: () => Promise<void>;
}) {
  const [intent, setIntent] = useState("");
  const [preview, setPreview] = useState<{ prepared: PreparedRun; command: RunRecipe } | null>(null);
  const inactive = !["queued", "running", "paused"].includes(thread.status);
  const request: RunRecipe = {
    thread_id: thread.thread_id, expected_revision: thread.revision, recipe_id: thread.recipe_id,
    document_ids: thread.document_ids ?? [],
    ...(intent.trim() ? { intent: intent.trim() } : {}),
    ...(recording?.prepared.selection ? { selection: recording.prepared.selection } : {}),
  };
  const previewRun = useMutation({
    mutationFn: async () => ({ prepared: requireData(await api.POST("/api/runs/preview", { body: request })), command: request }),
    onSuccess: setPreview,
    onError: onSaved,
  });
  const startRun = useMutation({
    mutationFn: async () => {
      if (!preview || preview.command.expected_revision !== thread.revision) throw new Error("The thread changed. Preview it again before running.");
      return requireData(await api.POST("/api/runs", { body: { ...preview.command, expected_prepared_sha256: preview.prepared.input_sha256 } }));
    },
    onSuccess: async () => { setPreview(null); await onSaved(); },
    onError: onSaved,
  });
  const retry = useMutation({
    mutationFn: async () => requireData(await api.POST("/api/threads/{thread_id}/retry", { params: { path: { thread_id: thread.thread_id } }, body: { expected_revision: thread.revision } })),
    onSuccess: onSaved,
    onError: onSaved,
  });
  const cancel = useMutation({
    mutationFn: async () => requireData(await api.POST("/api/runs/{thread_id}/cancel", { params: { path: { thread_id: thread.thread_id } }, body: { expected_revision: thread.revision, reason: "Owner cancelled this run" } })),
    onSuccess: onSaved,
    onError: onSaved,
  });
  const busy = previewRun.isPending || startRun.isPending || retry.isPending || cancel.isPending;
  const error = previewRun.error ?? startRun.error ?? retry.error ?? cancel.error;
  return <section className="thread-run-controls" aria-label="Run controls">
    {nodes?.reason && <p>{nodes.reason}</p>}
    {inactive && <details><summary>{thread.prepared ? "New attempt" : "Run this pipeline"}</summary>
      <label>Request for this attempt<textarea value={intent} onChange={event => { setIntent(event.target.value); setPreview(null); }} disabled={busy} /></label>
      <div className="thread-actions"><AppButton disabled={busy} onClick={() => previewRun.mutate()}>Preview run</AppButton>
        <AppButton variant="primary" disabled={busy || !preview || preview.command.expected_revision !== thread.revision} onClick={() => startRun.mutate()}>Run previewed pipeline</AppButton></div>
      {preview && <details open><summary>Frozen run preview</summary><p>{preview.prepared.steps.map(step => step.id).join(" → ")}</p>
        <p>Input {preview.prepared.input_sha256}</p><pre>{JSON.stringify(preview.prepared, null, 2)}</pre></details>}
    </details>}
    {thread.status === "failed" && thread.prepared && <AppButton disabled={busy} onClick={() => retry.mutate()}>Retry frozen run</AppButton>}
    {["queued", "running", "paused"].includes(thread.status) && <AppButton disabled={busy} variant="danger" onClick={() => cancel.mutate()}>Cancel run</AppButton>}
    {nodes?.nodes.some(node => node.automatic_when_valid) && <label><input type="checkbox" checked readOnly disabled />This recorded run accepts fully valid results automatically</label>}
    {error && <p role="alert">{error.message}</p>}
  </section>;
}
