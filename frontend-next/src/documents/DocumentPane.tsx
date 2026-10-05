import { internalLinkProps } from "../ui/internalLink";
import type { InternalLinkEvent } from "../ui/internalLink";
import { useState } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import type { components } from "../api/schema.generated";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import type { DocumentIdentity, DocumentRef } from "../sources/references";
import { referenceKey, sameDocument } from "../sources/references";
import SourceRevisionPanel from "../sources/SourceRevisionPanel";
import AcceptedAnnotations from "./AcceptedAnnotations";
import { useDocument } from "./useDocument";

type ArtifactRef = components["schemas"]["ArtifactRef"];
type AcceptedDocumentResult = components["schemas"]["AcceptedDocumentResult"];

export interface DocumentPaneProps {
  reference: DocumentIdentity | DocumentRef;
  branch?: string;
  onOpenReference: (reference: DocumentRef, event?: InternalLinkEvent) => void;
  onOpenResult?: (reference: ArtifactRef, event?: InternalLinkEvent) => void;
  vocabulary?: components["schemas"]["CorpusVocabulary"];
}

export default function DocumentPane(props: DocumentPaneProps) {
  return <DocumentContent key={referenceKey(props.reference)} {...props} />;
}

function DocumentContent({ reference, branch = "main", onOpenReference, onOpenResult, vocabulary }: DocumentPaneProps) {
  const [resultType, setResultType] = useState("");
  const source = useDocument(reference, branch);
  const results = useInfiniteQuery({
    queryKey: ["document-results", referenceKey(reference), source.data?.source.document_key, branch, resultType],
    enabled: source.data !== undefined,
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam, signal }) => {
      if (!source.data) throw new Error("Load the document before its results.");
      const response = requireData(await api.GET("/api/corpus/documents/{document_key}/results", {
        params: { path: { document_key: source.data.source.document_key }, query: {
          type: resultType || undefined, revision: reference.revision, branch, limit: 25, after: pageParam,
        } }, signal,
      }));
      if (!sameDocument(response.selected, source.data.source.revision.document))
        throw new Error("The result selection differs from the displayed source revision.");
      return response;
    },
    getNextPageParam: page => page.next_after ?? undefined,
  });
  const types = Array.from(new Set(["annotations", "model", "extraction",
    ...(source.data?.results.items.map(item => item.result_type) ?? [])]));
  return <article className="space-y-5" aria-label={`${vocabulary?.document_singular ?? "Document"} ${reference.document_id}`}>
    <header><h2 className="text-xl font-semibold">{reference.document_id}</h2>
      <p className="text-sm">{reference.corpus_id} · {branch}</p></header>
    {source.isPending && <p role="status">Loading document…</p>}
    {source.error && <p role="alert">{source.error.message}</p>}
    {source.data && <>
      <section aria-label="Exact source text" className="space-y-3">
        <p className="text-sm">Source revision: {source.data.source.revision.document.revision}</p>
        {source.data.source.revision.sections.map((text, index) => <div key={index}>
          <h3>{index === 0 ? vocabulary?.sections?.first ?? "Segment" : vocabulary?.sections?.following ?? "Segment"} {index + 1}</h3>
          <pre className="whitespace-pre-wrap break-words">{text}</pre>
        </div>)}
      </section>
      <SourceRevisionPanel reference={source.data.source.revision.document}
        onOpenReference={onOpenReference} vocabulary={vocabulary} />
      <section aria-label="Accepted document results" className="space-y-3">
        <h3>Accepted results{reference.revision ? " for this source revision" : ""}</h3>
        <label>Result type<select className={FORM_CONTROL_CLASS} value={resultType}
          onChange={event => setResultType(event.target.value)}>
          <option value="">All result types</option>
          {types.map(type => <option key={type} value={type}>{type}</option>)}
        </select></label>
        {results.isPending && <p role="status">Loading accepted results…</p>}
        {results.error && <p role="alert">{results.error.message}</p>}
        {results.data && results.data.pages.every(page => page.items.length === 0) && <p>No accepted results for this selection.</p>}
        {results.data?.pages.flatMap(page => page.items).map(item => <AcceptedLayer key={item.receipt.operation_id}
          item={item} onOpenReference={onOpenReference} onOpenResult={onOpenResult} vocabulary={vocabulary} />)}
        {results.hasNextPage && <AppButton disabled={results.isFetchingNextPage}
          onClick={() => void results.fetchNextPage()}>More accepted results</AppButton>}
      </section>
    </>}
  </article>;
}

function AcceptedLayer({ item, onOpenReference, onOpenResult, vocabulary }: {
  item: AcceptedDocumentResult; onOpenReference: (reference: DocumentRef, event?: InternalLinkEvent) => void;
  onOpenResult?: (reference: ArtifactRef, event?: InternalLinkEvent) => void; vocabulary?: components["schemas"]["CorpusVocabulary"];
}) {
  const exact = item.documents.length === 1 ? item.documents[0] : null;
  return <section className="app-panel space-y-3 p-4" aria-label={`Accepted ${item.result_type}`}>
    <h4>{item.result_type} · accepted revision {item.accepted_revision}</h4>
    <p>{item.current_acceptance ? "Current acceptance" : "Historical acceptance"} · {item.receipt.actor_id}</p>
    {!item.matches_selected_revision && <p>This result uses another source revision.</p>}
    <div className="flex flex-wrap gap-2">{item.documents.map(reference => <AppButton key={referenceKey(reference)}
      {...internalLinkProps(onOpenReference, reference)}>Open source {reference.document_id} · {reference.revision}</AppButton>)}</div>
    {item.result_type === "annotations" && exact && <AcceptedAnnotations reference={exact}
      branch={item.branch} payload={item.result.payload} vocabulary={vocabulary} />}
    {onOpenResult && <AppButton {...internalLinkProps(onOpenResult, item.result.reference)}>Open recorded result</AppButton>}
    <details><summary>Recorded payload and provenance</summary>
      <pre className="overflow-auto whitespace-pre-wrap">{typeof item.result.payload === "string"
        ? item.result.payload : JSON.stringify(item.result.payload, null, 2)}</pre>
      <p>Acceptance run: {item.provenance.acceptance_run_id}</p>
      <p>Acceptance thread: {item.provenance.acceptance_thread_id}</p>
      <p>Snapshot: {item.snapshot_sha256}</p>
      {item.provenance.producer && <p>Producer thread: {item.provenance.producer.thread_id}</p>}
    </details>
  </section>;
}
