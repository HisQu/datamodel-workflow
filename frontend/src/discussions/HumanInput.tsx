import React, { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import AppButton from "../components/ui/AppButton";
import { objectPayload, requireData, requireOwner, sameReference } from "./contracts";
import type { Recording, Result, Run, Schema } from "./contracts";
import { useActiveScope } from "./useActiveScope";
import AnnotationResult, { annotationDraft } from "./AnnotationResult";
import ModelMergeEditor from "./ModelMergeEditor";

export default function HumanInput({ ownerId, run, node, step, target, recording, onSaved }: {
  ownerId: string; run: Run; node: Schema["RunNode"]; step: Schema["StepView"];
  target?: Result; recording: Recording; onSaved: () => Promise<void>;
}) {
  const client = useBackendClient();
  const active = useActiveScope();
  const [reason, setReason] = useState("");
  const [authored, setAuthored] = useState(() => JSON.stringify(target?.payload ?? {}, null, 2));
  const [parseError, setParseError] = useState<string>();
  const operation = useRef(crypto.randomUUID());
  const assigned = node.awaiting_actor_id === ownerId;
  const mutation = useMutation({
    mutationFn: async (payload: Record<string, unknown>) => {
      if (!active.current || !assigned || !reason.trim()) throw new Error("A reason and assigned reviewer are required.");
      const body: Schema["HumanStepInput"] = { expected_revision: run.revision,
        input: { actor_id: ownerId, step_id: node.id, reason: reason.trim(), payload } };
      return requireOwner(requireData(await client.POST("/api/runs/{thread_id}/human-input", {
        params: { path: { thread_id: run.thread_id } }, body,
      })), ownerId);
    },
    onSuccess: () => { if (active.current) return onSaved(); },
    onError: () => { if (active.current) void onSaved(); },
  });
  const review = step.output === "decision", accept = step.output === "accepted";
  const blocked = mutation.isPending || !assigned;
  const canSubmit = !blocked && !!reason.trim() && (!(review || accept || step.output === "edit") || !!target);
  const usesSource = target && (target.reference.origin?.attempt_id === recording.prepared.run_id
    || (recording.prepared.context_reference && sameReference(target.reference, recording.prepared.context_reference)));
  const source = usesSource && recording.prepared.documents.length === 1 ? recording.prepared.documents[0] : undefined;
  let draft: Schema["AnnotationDraft"] | undefined;
  try { draft = target?.reference.kind === "annotations" && step.output === "edit" ? annotationDraft(JSON.parse(authored)) : undefined; } catch { /* Submit reports invalid JSON. */ }
  function submitAuthored() {
    try {
      const payload: unknown = JSON.parse(authored);
      if (!objectPayload(payload)) throw new Error("Enter a JSON result object.");
      setParseError(undefined); mutation.mutate(payload);
    } catch (error) { setParseError(error instanceof Error ? error.message : "Enter a JSON result object."); }
  }
  return <section className="discussion-human-input discussion-form" aria-label={`Human input ${node.id}`}>
    <h3 className="app-section-title">{accept ? "Accept result" : review ? "Review result" : step.output === "edit" ? "Edit result" : "Your input"}</h3>
    {target && <details><summary>Selected result</summary><p>{target.reference.producer_id} · {target.reference.sha256}</p>
      <pre>{JSON.stringify(target.payload, null, 2)}</pre></details>}
    {!assigned && <p className="app-text-muted">Waiting for the assigned reviewer.</p>}
    {!target && (review || accept || step.output === "edit") && <p role="alert">The selected result is unavailable. Refresh this thread.</p>}
    <label className="app-label">Reason<textarea className="app-input w-full" rows={2} value={reason} disabled={blocked}
      onChange={event => setReason(event.target.value)} /></label>
    {draft && source && <AnnotationResult draft={draft} source={source} onChange={blocked ? undefined : value => setAuthored(JSON.stringify(value, null, 2))} />}
    {step.output === "edit" && target?.reference.kind === "model" && <ModelMergeEditor key={JSON.stringify(target.reference)}
      ownerId={ownerId} reference={target.reference} disabled={blocked} onUseProposal={proposal => { setAuthored(JSON.stringify(proposal, null, 2)); setParseError(undefined); }} />}
    {!review && !accept && <label className="app-label">Result<textarea className="app-input w-full" rows={6} value={authored}
      disabled={blocked} spellCheck={false} onChange={event => setAuthored(event.target.value)} /></label>}
    <div className="discussion-actions">{review ? <>
      <AppButton size="sm" variant="primary" disabled={!canSubmit} onClick={() => mutation.mutate({ decision: "accept" })}>Mark reviewed</AppButton>
      <AppButton size="sm" disabled={!canSubmit} onClick={() => mutation.mutate({ decision: "change" })}>Request changes</AppButton>
      <AppButton size="sm" variant="danger" disabled={!canSubmit} onClick={() => mutation.mutate({ decision: "reject" })}>Reject</AppButton>
    </> : accept ? <AppButton size="sm" variant="primary" disabled={!canSubmit} onClick={() => mutation.mutate({ operation_id: operation.current })}>Accept result</AppButton>
      : <AppButton size="sm" variant="primary" disabled={!canSubmit} onClick={submitAuthored}>Submit {step.output === "edit" ? "edit" : "input"}</AppButton>}</div>
    {(mutation.error || parseError) && <p role="alert">{mutation.error?.message ?? parseError}</p>}
  </section>;
}
