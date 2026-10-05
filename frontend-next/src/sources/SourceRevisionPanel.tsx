import { internalLinkProps } from "../ui/internalLink";
import type { InternalLinkEvent } from "../ui/internalLink";
import { useEffect, useRef, useState } from "react";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError, requireData } from "../api/client";
import type { components } from "../api/schema.generated";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import type { DocumentRef } from "./references";
import { referenceKey, sameDocument } from "./references";
import { applyTextareaEdit, textareaProjection } from "./textareaEdit";
import SourceDerivativePanel from "./SourceDerivativePanel";

type SourceView = components["schemas"]["SourceView"];
type SourcePreview = components["schemas"]["SourcePreview"];

export interface SourceRevisionPanelProps {
  reference: DocumentRef;
  onOpenReference: (reference: DocumentRef, event?: InternalLinkEvent) => void;
  vocabulary?: components["schemas"]["CorpusVocabulary"];
}

export default function SourceRevisionPanel(props: SourceRevisionPanelProps) {
  return <SourcePanel key={referenceKey(props.reference)} {...props} />;
}

function SourcePanel({ reference, onOpenReference, vocabulary }: SourceRevisionPanelProps) {
  const queryClient = useQueryClient();
  const source = useQuery({
    queryKey: ["source", referenceKey(reference)],
    queryFn: async ({ signal }) => {
      const view = requireData(await api.GET("/api/corpus/source", {
        params: { query: { document_id: reference.document_id, revision: reference.revision } }, signal,
      }));
      if (!sameDocument(view.revision.document, reference))
        throw new Error("The source response does not match the requested revision.");
      return view;
    },
  });
  const history = useInfiniteQuery({
    queryKey: ["source-history", reference.project_id, reference.corpus_id, reference.document_id],
    initialPageParam: undefined as string | undefined,
    enabled: source.data !== undefined,
    queryFn: async ({ pageParam, signal }) => requireData(await api.GET("/api/corpus/history", {
      params: { query: { document_id: reference.document_id, before: pageParam, limit: 25 } }, signal,
    })),
    getNextPageParam: page => page.next_before ?? undefined,
  });
  function changed(next: DocumentRef) {
    onOpenReference(next);
    void Promise.all(["source", "source-history", "document", "document-results"].map(key =>
      queryClient.invalidateQueries({ queryKey: [key] })));
  }
  return <section className="space-y-4" aria-label="Source revisions">
    <h3>Source revisions</h3>
    {source.isPending && <p role="status">Loading source revision…</p>}
    {source.error && <p role="alert">{source.error.message}</p>}
    {source.data && <>
      <div className="flex flex-wrap gap-2">
        <AppButton {...internalLinkProps(onOpenReference, source.data.original)}>Original source</AppButton>
        <AppButton {...internalLinkProps(onOpenReference, source.data.current)}>Current source</AppButton>
      </div>
      <p className="text-sm">{source.data.revision.author_id}: {source.data.revision.reason}</p>
      <SourceEditor key={referenceKey(source.data.revision.document)} view={source.data}
        onSaved={changed} onConflict={() => void source.refetch()} vocabulary={vocabulary} />
      <SourceDerivativePanel view={source.data} onOpenReference={onOpenReference} />
    </>}
    {source.data && <details><summary>Revision history</summary>
      {history.isPending && <p role="status">Loading history…</p>}
      {history.error && <p role="alert">{history.error.message}</p>}
      <ul>{history.data?.pages.flatMap(page => page.items).map(item => <li key={referenceKey(item.document)}>
        <AppButton {...internalLinkProps(onOpenReference, item.document)}>{item.document.revision}</AppButton>
        <span> {item.author_id}: {item.reason}</span>
      </li>)}</ul>
      {history.hasNextPage && <AppButton disabled={history.isFetchingNextPage}
        onClick={() => void history.fetchNextPage()}>Older revisions</AppButton>}
    </details>}
  </section>;
}

function SourceEditor({ view, onSaved, onConflict, vocabulary }: {
  view: SourceView; onSaved: (reference: DocumentRef, event?: InternalLinkEvent) => void;
  onConflict: () => void;
  vocabulary?: components["schemas"]["CorpusVocabulary"];
}) {
  const [sections, setSections] = useState(view.revision.sections);
  const [reason, setReason] = useState("");
  const [preview, setPreview] = useState<{ identity: string; result: SourcePreview } | null>(null);
  const [editError, setEditError] = useState("");
  const active = useRef(true);
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  const pendingSave = useRef<{ identity: string; operation: string } | null>(null);
  const identity = JSON.stringify([view.current, sections, reason.trim()]);
  const latestIdentity = useRef(identity);
  latestIdentity.current = identity;
  const editable = view.can_edit && view.activated && sameDocument(view.revision.document, view.current);
  const changed = JSON.stringify(sections) !== JSON.stringify(view.revision.sections);
  const body: components["schemas"]["SourceEdit"] = {
    document_id: view.revision.document.document_id, expected_revision: view.revision.document.revision,
    sections, reason: reason.trim(),
  };
  const previewRequest = useMutation({
    mutationFn: async () => {
      const captured = identity;
      const result = requireData(await api.POST("/api/corpus/preview", { body }));
      if (!result.current || !sameDocument(result.current, view.current))
        throw new Error("The current source changed. Reload it before saving.");
      return { identity: captured, result };
    },
    onSuccess: result => { if (active.current && result.identity === latestIdentity.current) setPreview(result); },
    onError: error => { if (active.current && error instanceof ApiError && error.status === 409) onConflict(); },
  });
  const save = useMutation({
    mutationFn: async () => {
      if (!pendingSave.current || pendingSave.current.identity !== identity)
        pendingSave.current = { identity, operation: crypto.randomUUID() };
      return requireData(await api.POST("/api/corpus/revisions", {
        body: { ...body, operation_id: pendingSave.current.operation },
      }));
    },
    onSuccess: result => {
      if (!active.current) return;
      setSections(view.revision.sections); setReason(""); setPreview(null); pendingSave.current = null;
      onSaved(result.revision.document);
    },
    onError: error => { if (active.current && error instanceof ApiError && error.status === 409) onConflict(); },
  });
  const error = previewRequest.error ?? save.error;
  const busy = previewRequest.isPending || save.isPending;
  const conflict = error instanceof ApiError && error.status === 409;
  const validPreview = preview?.identity === identity && !conflict;
  function invalidate() {
    setPreview(null); setEditError(""); pendingSave.current = null;
    previewRequest.reset(); save.reset();
  }
  if (!editable && !changed) return <p className="text-sm">This source revision is read-only.</p>;
  return <details><summary>Edit current source</summary>
    <div className="space-y-3">
      {!editable && <p role="status">Your unsaved correction is kept against this revision. Open the current source to compare it.</p>}
      {sections.map((text, index) => <label className="block" key={index}>
        {index === 0 ? vocabulary?.sections?.first ?? "Segment" : vocabulary?.sections?.following ?? "Segment"} {index + 1}
        <textarea className={FORM_CONTROL_CLASS} rows={5} value={textareaProjection(text).value}
          disabled={busy || !editable} onChange={event => {
            try {
              const updated = applyTextareaEdit(text, event.target.value);
              setSections(previous => previous.map((part, position) => position === index ? updated : part));
              invalidate();
            } catch (cause) { setEditError(cause instanceof Error ? cause.message : "This text edit cannot be applied."); }
          }} />
      </label>)}
      <label className="block">Reason for correction<input className={FORM_CONTROL_CLASS}
        value={reason} disabled={busy || !editable} onChange={event => { setReason(event.target.value); invalidate(); }} /></label>
      {editError && <p role="alert">{editError}</p>}
      {error && <p role="alert">{conflict
        ? "The source changed. Your correction is kept; open the current source and compare it before trying again."
        : error.message}</p>}
      <AppButton disabled={!editable || busy || !changed || !reason.trim() || Boolean(editError)}
        onClick={() => { setPreview(null); save.reset(); previewRequest.mutate(); }}>Preview correction</AppButton>
      {validPreview && <pre className="overflow-auto whitespace-pre-wrap" aria-label="Correction preview">{preview.result.diff}</pre>}
      <AppButton variant="primary" disabled={!editable || busy || !validPreview || !changed || !reason.trim() || Boolean(editError)}
        onClick={() => save.mutate()}>Save source revision</AppButton>
    </div>
  </details>;
}
