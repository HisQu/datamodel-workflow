import { useLayoutEffect, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import AppButton from "../ui/AppButton";
import type { RunNode, StepResult, StepView, Thread, JsonValue } from "./threadTypes";
import { jsonObject } from "./threadTypes";
import AnnotationResult from "./AnnotationResult";
import { annotationDraft } from "./annotationPayload";
import type { SourceDocument } from "./annotationPayload";
import ModelMergeEditor from "../ontology/ModelMergeEditor";
import type { ModelMergeEditorProps } from '../ontology/ModelMergeEditor';

interface PendingHumanInputProps {
  thread: Thread; node: RunNode; step: StepView; accountId: string;
  target?: StepResult; source?: SourceDocument; onSaved: () => Promise<void>; onRefresh: () => Promise<void>;
  onOpenOntology?: ModelMergeEditorProps['onOpenOntology'];
}

export default function PendingHumanInput(props: PendingHumanInputProps) {
  const scopeKey = JSON.stringify([props.accountId, props.thread.thread_id, props.thread.prepared?.run_id, props.node.id, props.target?.reference]);
  return <ScopedPendingHumanInput key={scopeKey} {...props} scopeKey={scopeKey} />;
}

function ScopedPendingHumanInput({ thread, node, step, accountId, target, source, onSaved, onRefresh, scopeKey, onOpenOntology }: PendingHumanInputProps & { scopeKey: string }) {
  const [reason, setReason] = useState("");
  const [authored, setAuthored] = useState(() => JSON.stringify(target?.payload ?? {}, null, 2));
  const [parseError, setParseError] = useState<string | null>(null);
  const operation = useRef(crypto.randomUUID());
  const active = useRef(true);
  useLayoutEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  const mutation = useMutation({
    mutationFn: async (payload: Record<string, JsonValue>) => requireData(await api.POST("/api/runs/{thread_id}/human-input", {
      params: { path: { thread_id: thread.thread_id } },
      body: { expected_revision: thread.revision, input: { actor_id: accountId, step_id: node.id, reason: reason.trim(), payload } },
    })),
    onSuccess: () => { if (active.current) return onSaved(); },
    onError: () => { if (active.current) return onRefresh(); },
  });
  const canSubmit = reason.trim().length > 0 && !mutation.isPending && node.awaiting_actor_id === accountId;
  const review = step.output === "decision";
  const accept = step.output === "accepted";
  let annotations;
  try { annotations = target?.reference.kind === "annotations" && step.output === "edit" ? annotationDraft(JSON.parse(authored)) : undefined; } catch { /* The JSON editor reports malformed authored input on submit. */ }
  function submitAuthored() {
    try {
      const payload: unknown = JSON.parse(authored);
      if (!jsonObject(payload)) throw new Error("Enter a result object.");
      setParseError(null);
      mutation.mutate(payload);
    } catch (error) { setParseError(error instanceof Error ? error.message : "The result could not be read."); }
  }
  return <section className="thread-human-input" aria-label={`Pending ${node.id}`}>
    <h3>{accept ? "Accept this exact result" : review ? "Review this exact result" : step.output === "edit" ? "Edit this exact result" : `Your input · ${node.id}`}</h3>
    {node.reason && <p>{node.reason}</p>}
    {node.awaiting_actor_id !== accountId && <p>This step is waiting for its assigned reviewer.</p>}
    <label>Reason<textarea value={reason} onChange={event => setReason(event.target.value)} disabled={mutation.isPending} /></label>
    {annotations && source && <AnnotationResult draft={annotations} source={source} onChange={mutation.isPending ? undefined : draft => setAuthored(JSON.stringify(draft, null, 2))} />}
    {step.output === "edit" && target?.reference.kind === "model" && <ModelMergeEditor
      reference={target.reference} accountId={accountId} scopeKey={scopeKey}
      onOpenOntology={onOpenOntology}
      disabled={mutation.isPending || node.awaiting_actor_id !== accountId}
      onUseProposal={proposal => { setAuthored(JSON.stringify(proposal, null, 2)); setParseError(null); }} />}
    {!review && !accept && <label>{step.output === "edit" ? "Authored result" : `${node.output_type} input`}<textarea className="thread-result-editor" value={authored} onChange={event => setAuthored(event.target.value)} disabled={mutation.isPending} spellCheck={false} /></label>}
    <div className="thread-actions">
      {review ? <>
        <AppButton variant="primary" disabled={!canSubmit} onClick={() => mutation.mutate({ decision: "accept" })}>Mark reviewed</AppButton>
        <AppButton disabled={!canSubmit} onClick={() => mutation.mutate({ decision: "change" })}>Request changes</AppButton>
        <AppButton variant="danger" disabled={!canSubmit} onClick={() => mutation.mutate({ decision: "reject" })}>Reject</AppButton>
      </> : accept ? <AppButton variant="primary" disabled={!canSubmit} onClick={() => mutation.mutate({ operation_id: operation.current })}>Accept result</AppButton>
        : <AppButton variant="primary" disabled={!canSubmit} onClick={submitAuthored}>Submit {step.output === "edit" ? "edit for checking" : "input"}</AppButton>}
    </div>
    {(mutation.error || parseError) && <p role="alert">{mutation.error?.message ?? parseError}</p>}
  </section>;
}
