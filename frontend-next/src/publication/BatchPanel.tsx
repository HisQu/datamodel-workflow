import { useLayoutEffect, useRef, useState } from "react";
import AppButton from "../ui/AppButton";
import { useUiTranslation } from "../i18n/useUiTranslation";
import { batchPort } from "./ports";
import { useRequestScope } from "./useRequestScope";
import type { Batch, BatchPreview, BatchRequest, StartBatch } from "./types";

export interface BatchPanelProps {
  ownerId: string;
  /** Selected canonical release/model, recipe, provider and automation policy. */
  request: BatchRequest;
  maxDocuments: number;
  onStarted?: (batch: Batch) => void;
  onOpenThread?: (threadId: string) => void;
}

export default function BatchPanel({ ownerId, request, maxDocuments, onStarted, onOpenThread }: BatchPanelProps) {
  const { t } = useUiTranslation();
  const identity = JSON.stringify([ownerId, request, maxDocuments]);
  const scope = useRequestScope(identity);
  const [documents, setDocuments] = useState(request.document_ids.join("\n"));
  const [intent, setIntent] = useState(request.intent);
  const [preview, setPreview] = useState<{ identity: string; request: BatchRequest; result: BatchPreview }>();
  const [batch, setBatch] = useState<Batch>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const operation = useRef<{ identity: string; id: string } | undefined>(undefined);
  const documentIds = documents.split(/[\n,;]+/).map(value => value.trim()).filter(Boolean);
  const valid = documentIds.length > 0 && documentIds.length <= maxDocuments && new Set(documentIds).size === documentIds.length && Boolean(intent.trim());
  const body: BatchRequest = { ...request, document_ids: documentIds, intent: intent.trim() };
  const commandIdentity = JSON.stringify([identity, body]);
  const current = useRef(commandIdentity); current.current = commandIdentity;
  const exactPreview = preview?.identity === commandIdentity ? preview : undefined;
  useLayoutEffect(() => {
    setDocuments(request.document_ids.join("\n")); setIntent(request.intent);
    setPreview(undefined); setBatch(undefined); setBusy(false); setError(undefined); operation.current = undefined;
  // JSON identity covers every generated request field, including account and automation.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [identity]);
  const prepare = async () => {
    if (!valid) return;
    const ticket = scope.capture(); const captured = structuredClone(body);
    setBusy(true); setError(undefined); setPreview(undefined);
    try {
      const result = await batchPort.preview(captured);
      if (scope.accepts(ticket) && current.current === commandIdentity) setPreview({ identity: commandIdentity, request: captured, result });
    } catch (cause) { if (scope.accepts(ticket) && current.current === commandIdentity) setError(cause instanceof Error ? cause.message : String(cause)); }
    finally { if (scope.accepts(ticket)) setBusy(false); }
  };
  const start = async () => {
    if (!exactPreview) return;
    const ticket = scope.capture();
    if (operation.current?.identity !== commandIdentity) operation.current = { identity: commandIdentity, id: `batch_${crypto.randomUUID().replace(/-/g, "")}` };
    const captured: StartBatch = { ...structuredClone(exactPreview.request), batch_id: operation.current.id,
      expected_prepared_sha256: exactPreview.result.prepared_input_sha256 };
    setBusy(true); setError(undefined);
    try {
      const result = await batchPort.start(captured);
      if (scope.accepts(ticket) && current.current === commandIdentity) {
        setBatch(result); setPreview(undefined); operation.current = undefined; onStarted?.(result);
      }
    } catch (cause) { if (scope.accepts(ticket) && current.current === commandIdentity) setError(cause instanceof Error ? cause.message : String(cause)); }
    finally { if (scope.accepts(ticket)) setBusy(false); }
  };
  return <section className="app-card space-y-3 p-4" aria-label={t("publication.batchTitle")}>
    <h3>{t("publication.batchTitle")}</h3>
    <p className="app-help-text">{t("publication.batchNotice", { count: maxDocuments })}</p>
    <label className="app-label">{t("publication.batchDocuments")}<textarea className="app-input w-full" value={documents} disabled={busy} onChange={event => setDocuments(event.target.value)} /></label>
    <label className="app-label">{t("publication.batchIntent")}<textarea className="app-input w-full" value={intent} disabled={busy} onChange={event => setIntent(event.target.value)} /></label>
    <AppButton disabled={busy || !valid} onClick={() => void prepare()}>{t("publication.previewBatch")}</AppButton>
    {exactPreview && <>
      <details><summary>{t("publication.batchPreview")}</summary>
        <pre>{JSON.stringify(exactPreview.result.items, null, 2)}</pre>
        <code>{exactPreview.result.prepared_input_sha256}</code>
      </details>
      <AppButton variant="primary" disabled={busy} onClick={() => void start()}>{t("publication.startBatch")}</AppButton>
    </>}
    {batch && <div role="status"><p>{batch.batch_id}: {batch.finished}/{batch.total}</p>
      <ul>{batch.items.map(item => <li key={item.thread_id}><AppButton size="sm" onClick={() => onOpenThread?.(item.thread_id)} disabled={!onOpenThread}>{item.document_id}</AppButton> {item.status}</li>)}</ul>
    </div>}
    {error && <p role="alert" className="app-error-text">{error}</p>}
  </section>;
}
