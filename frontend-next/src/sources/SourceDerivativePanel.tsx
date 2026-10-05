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

type SourceView = components["schemas"]["SourceView"];
type DerivativeSummary = components["schemas"]["DerivativeSummary"];
type DerivativePreview = components["schemas"]["DerivativePreview"];

export default function SourceDerivativePanel({ view, onOpenReference }: {
  view: SourceView; onOpenReference: (reference: DocumentRef, event?: InternalLinkEvent) => void;
}) {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<Pick<DerivativeSummary, "name" | "revision"> | null>(null);
  const [name, setName] = useState("");
  const [recipeKey, setRecipeKey] = useState("");
  const [reason, setReason] = useState("");
  const [preview, setPreview] = useState<{ identity: string; result: DerivativePreview } | null>(null);
  const active = useRef(true);
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  const recipes = view.derivative_recipes ?? [];
  const recipe = recipes.find(item => `${item.kind}:${item.version}` === recipeKey) ?? recipes[0];
  const editable = view.can_edit && view.activated && sameDocument(view.current, view.revision.document);
  const identity = JSON.stringify([view.current, name.trim(), recipe, reason.trim()]);
  const latestIdentity = useRef(identity);
  latestIdentity.current = identity;
  const history = useInfiniteQuery({
    queryKey: ["source-derivatives", referenceKey(view.current)],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam, signal }) => requireData(await api.GET("/api/corpus/derivatives", {
      params: { query: { document_id: view.current.document_id, before: pageParam, limit: 25 } }, signal,
    })),
    getNextPageParam: page => page.next_before ?? undefined,
  });
  const detail = useQuery({
    queryKey: ["source-derivative", referenceKey(view.current), selected?.name, selected?.revision],
    enabled: selected !== null,
    queryFn: async ({ signal }) => {
      if (!selected) throw new Error("Choose a derivative to inspect.");
      return requireData(await api.GET("/api/corpus/derivative", {
        params: { query: { document_id: view.current.document_id, name: selected.name,
          revision: selected.revision } }, signal,
      }));
    },
  });
  function request(): components["schemas"]["DerivativeRequest"] {
    if (!recipe) throw new Error("No segmentation recipe is available.");
    return { document_id: view.current.document_id, expected_revision: view.current.revision,
      name: name.trim(), recipe_kind: recipe.kind, recipe_version: recipe.version };
  }
  const prepare = useMutation({
    mutationFn: async () => {
      const captured = identity;
      const result = requireData(await api.POST("/api/corpus/derivatives/preview", { body: request() }));
      if (!sameDocument(result.current, view.current) || !sameDocument(result.proposal.source, view.current))
        throw new Error("The source changed. Reload it before preparing this derivative.");
      return { identity: captured, result };
    },
    onSuccess: result => { if (active.current && result.identity === latestIdentity.current) setPreview(result); },
  });
  const save = useMutation({
    mutationFn: async () => requireData(await api.POST("/api/corpus/derivatives", {
      body: { ...request(), reason: reason.trim() },
    })),
    onSuccess: async result => {
      if (!active.current) return;
      setPreview(null); setName(""); setReason("");
      await queryClient.invalidateQueries({ queryKey: ["source-derivatives"] });
      // Inspect the exact saved revision, never a synthetic local derivative.
      setSelected({ name: result.derivative.name, revision: result.derivative.revision });
    },
  });
  const error = prepare.error ?? save.error;
  const conflict = error instanceof ApiError && error.status === 409;
  const busy = prepare.isPending || save.isPending;
  const exactPreview = preview?.identity === identity ? preview.result.proposal : null;
  function invalidate() { setPreview(null); prepare.reset(); save.reset(); }
  return <details><summary>Reviewed source derivatives</summary>
    <div className="space-y-3">
      {history.isPending && <p role="status">Loading derivatives…</p>}
      {history.error && <p role="alert">{history.error.message}</p>}
      {history.data && history.data.pages.every(page => page.items.length === 0) && <p>No reviewed derivatives.</p>}
      <ul>{history.data?.pages.flatMap(page => page.items).map(item => <li key={`${item.derivative.name}:${item.derivative.revision}`}>
        <AppButton onClick={() => setSelected(item.derivative)}>{item.derivative.name}</AppButton>
        <span> — {item.current_source ? "current source" : "older source revision"}</span>
      </li>)}</ul>
      {history.hasNextPage && <AppButton disabled={history.isFetchingNextPage}
        onClick={() => void history.fetchNextPage()}>Older derivatives</AppButton>}
      {selected && detail.isPending && <p role="status">Loading derivative…</p>}
      {detail.error && <p role="alert">{detail.error.message}</p>}
      {detail.data && <section aria-label="Reviewed derivative">
        <h4>{detail.data.derivative.name}</h4>
        <p>{detail.data.derivative.reviewed_by}: {detail.data.derivative.review_reason}</p>
        <AppButton {...internalLinkProps(onOpenReference, detail.data.derivative.source)}>Open exact derivative source</AppButton>
        <SegmentList proposal={detail.data.derivative} />
      </section>}
      {editable && <fieldset className="space-y-2" disabled={busy}>
        <legend>Prepare a source derivative</legend>
        <label className="block">Derivative name<input className={FORM_CONTROL_CLASS} value={name}
          onChange={event => { setName(event.target.value); invalidate(); }} /></label>
        <label className="block">Segmentation recipe<select className={FORM_CONTROL_CLASS}
          value={recipe ? `${recipe.kind}:${recipe.version}` : ""}
          onChange={event => { setRecipeKey(event.target.value); invalidate(); }}>
          {recipes.map(item => <option key={`${item.kind}:${item.version}`} value={`${item.kind}:${item.version}`}>{item.label}</option>)}
        </select></label>
        {recipe && <p className="text-sm">{recipe.description}</p>}
        <label className="block">Review reason<input className={FORM_CONTROL_CLASS} value={reason}
          onChange={event => { setReason(event.target.value); invalidate(); }} /></label>
        {error && <p role="alert">{error instanceof ApiError && error.status === 409
          ? "The source changed. Open the current source before preparing this derivative again." : error.message}</p>}
        <AppButton disabled={busy || !name.trim() || !recipe || !reason.trim()}
          onClick={() => { setPreview(null); save.reset(); prepare.mutate(); }}>Preview derivative</AppButton>
        {exactPreview && <SegmentList proposal={exactPreview} />}
        <AppButton variant="primary" disabled={busy || !exactPreview || !reason.trim() || conflict}
          onClick={() => save.mutate()}>Save reviewed derivative</AppButton>
      </fieldset>}
    </div>
  </details>;
}

function SegmentList({ proposal }: { proposal: components["schemas"]["SegmentationProposal"] }) {
  return <ol>{proposal.segments.map(segment => <li key={segment.reference.segment_id}>
    <p className="text-sm">{segment.reference.segment_id} · {segment.reference.start}–{segment.reference.end} code points</p>
    <pre className="whitespace-pre-wrap">{segment.text}</pre>
  </li>)}</ol>;
}
