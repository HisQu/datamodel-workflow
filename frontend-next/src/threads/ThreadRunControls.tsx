import { internalLinkProps } from "../ui/internalLink";
import type { InternalLinkEvent } from "../ui/internalLink";
import { useMutation } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import AppButton from "../ui/AppButton";
import type { Thread, RunNodes } from "./threadTypes";

export default function ThreadRunControls({ thread, nodes, onSaved, onOpenPipeline }: {
  thread: Thread; nodes?: RunNodes; onSaved: () => Promise<void>; onOpenPipeline: (threadId: string, runId?: string, event?: InternalLinkEvent) => void;
}) {
  const inactive = !["queued", "running", "paused"].includes(thread.status);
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
  const busy = retry.isPending || cancel.isPending;
  const error = retry.error ?? cancel.error;
  return <section className="thread-run-controls" aria-label="Run controls">
    {nodes?.reason && <p>{nodes.reason}</p>}
    {inactive && <AppButton disabled={busy} {...internalLinkProps(event => event ? onOpenPipeline(thread.thread_id, undefined, event) : onOpenPipeline(thread.thread_id))}>{thread.prepared ? "Prepare next attempt in pipeline" : "Prepare run in pipeline"}</AppButton>}
    {thread.status === "failed" && thread.prepared && <AppButton disabled={busy} onClick={() => retry.mutate()}>Retry frozen run</AppButton>}
    {["queued", "running", "paused"].includes(thread.status) && <AppButton disabled={busy} variant="danger" onClick={() => cancel.mutate()}>Cancel run</AppButton>}
    {nodes?.nodes.some(node => node.automatic_when_valid) && <label><input type="checkbox" checked readOnly disabled />This recorded run accepts fully valid results automatically</label>}
    {error && <p role="alert">{error.message}</p>}
  </section>;
}
