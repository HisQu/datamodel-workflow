import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import useBackendClient, { requireData } from "../../api/useBackendClient";
import type usePipelineRun from "../../pipeline/usePipelineRun";
import useCommandScope, { type Captured } from "../../pipeline/useCommandScope";
import { batchRequest } from "../../pipeline/batchRequest";
import { sourceKey, type Schema } from "../../pipeline/types";
import AppButton from "../ui/AppButton";

type BatchCommand = Captured<Schema["BatchRequest"]> & { recipeIdentity: string };
type Receipt = { request: BatchCommand; result: Schema["DatamodelBatchPreview"]; batchId: string };

export default function PipelineBatch({ run, ownerId, branch, canPrepare, onOpenThread }: {
  run: ReturnType<typeof usePipelineRun>; ownerId: string; branch: string; canPrepare: boolean; onOpenThread: (id: string) => void;
}) {
  const api = useBackendClient();
  const scope = useCommandScope(run.signature);
  const [receipt, setReceipt] = useState<Receipt>();
  const [batch, setBatch] = useState<Schema["ThreadBatchView"]>();
  const capabilities = useQuery({ queryKey: ["pipeline-capabilities", ownerId, branch],
    queryFn: async ({ signal }) => requireData(await api.GET("/api/threads/capabilities", { signal })) });
  let request: Schema["BatchRequest"] | undefined;
  let unavailable: string | undefined;
  try {
    if (run.recipe) request = batchRequest({ ownerId, branch, recipe: run.recipe, documents: run.sourceIds, intent: run.intent,
      references: run.references, selection: run.selectedModel?.selection ?? null, automation: run.automation,
      contextChoice: run.contextChoice, contextReference: run.contextReference, resultSeed: run.resultSeed,
      resultAlias: run.resultAlias, release: run.release, authority: run.authority });
  } catch (error) { unavailable = error instanceof Error ? error.message : "Check batch inputs."; }
  const prepare = useMutation({ mutationFn: async (captured: BatchCommand) => {
    if (!scope.current(captured.ticket)) throw new Error("Inputs changed. Preview the current batch.");
    const result = requireData(await api.POST("/api/batches/preview", { body: captured.command }));
    if (result.items.length !== captured.command.document_ids.length || new Set(result.items.map(item => item.document_id)).size !== result.items.length || result.items.some(item =>
      !captured.command.document_ids.includes(item.document_id) || sourceKey(item.preview.prompt.source, item.preview.prompt.set_id) !== captured.recipeIdentity))
      throw new Error("The batch resolved a different recipe revision. Reselect the saved recipe before previewing.");
    return result;
  }, onSuccess: (result, captured) => {
    if (scope.current(captured.ticket)) setReceipt({ request: captured, result, batchId: `batch_${crypto.randomUUID().replace(/-/g, "")}` });
  } });
  const start = useMutation({ mutationFn: async (captured: Receipt) => {
    if (!scope.current(captured.request.ticket)) throw new Error("Inputs changed. Preview the current batch.");
    return requireData(await api.POST("/api/batches", { body: { ...captured.request.command,
      batch_id: captured.batchId, expected_prepared_sha256: captured.result.prepared_input_sha256 } }));
  }, onSuccess: (value, captured) => {
    if (scope.current(captured.request.ticket)) { setBatch(value); setReceipt(undefined); }
  } });
  const progress = useQuery({ queryKey: ["pipeline-batch", ownerId, branch, batch?.batch_id], enabled: !!batch,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/batches/{batch_id}", { params: { path: { batch_id: batch!.batch_id } }, signal })),
    refetchInterval: value => value.state.data && value.state.data.finished < value.state.data.total ? 3000 : false });
  const active = receipt && scope.current(receipt.request.ticket) ? receipt : undefined;
  const busy = prepare.isPending || start.isPending;
  const error = prepare.error && prepare.variables && scope.current(prepare.variables.ticket) ? prepare.error
    : start.error && start.variables && scope.current(start.variables.request.ticket) ? start.error : undefined;
  const valid = canPrepare && run.seedBound && !!request && run.sourceIds.length <= (capabilities.data?.max_batch_documents ?? 0)
    && (!run.selectionKey || !!run.selectedModel?.is_available) && (!run.needsModel || !!run.selectedModel?.selection);
  const currentBatch = progress.data ?? batch;
  return <details className="app-card p-4"><summary>Batch</summary><div className="pipeline-fields">
    <p className="app-help-text">{run.sourceIds.length} documents{capabilities.data ? ` · limit ${capabilities.data.max_batch_documents}` : ""}</p>
    {unavailable && <p role="status" className="app-help-text">{unavailable}</p>}
    <div className="pipeline-toolbar"><AppButton disabled={!valid || busy} onClick={() => request && run.recipe && prepare.mutate({ ...scope.capture(request), recipeIdentity: sourceKey(run.recipe.source, run.recipe.id) })}>Preview batch</AppButton>
      <AppButton variant="primary" disabled={!valid || busy || !active} onClick={() => active && start.mutate(active)}>Start exact batch</AppButton></div>
    {active && <details open><summary>Prepared batch</summary><code>{active.result.prepared_input_sha256}</code>
      <ul>{active.result.items.map(item => <li key={item.document_id}>{item.document_id} · {item.preview.prompt.source.commit_sha}</li>)}</ul></details>}
    {currentBatch && <section aria-label="Batch progress"><p>{currentBatch.finished}/{currentBatch.total}</p><ul>{currentBatch.items.map(item => <li key={item.thread_id}>
      <AppButton size="xs" onClick={() => onOpenThread(item.thread_id)}>{item.document_id}</AppButton> {item.status}</li>)}</ul></section>}
    {[error, capabilities.error, progress.error].filter(Boolean).map((value, index) => <p key={index} role="alert" className="app-error-text">{value instanceof Error ? value.message : "Batch unavailable"}</p>)}
  </div></details>;
}
