import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthContext";
import useBackendClient, { requireData } from "../api/useBackendClient";
import type { components } from "../threads/api.generated";
import CQ from "../components/CQ";
import TtlMonacoEditor from "../components/ontology/TtlMonacoEditor";
import AppButton from "../components/ui/AppButton";
import AnnotationResult, { annotationDraft } from "../discussions/AnnotationResult";
import { artifactRefKey, sameArtifactRef } from "../types/artifactRef";
import ResultProvenance from "./ResultProvenance";

type Schema = components["schemas"];
export type ArtifactRef = Schema["ArtifactRef"];
export type DocumentRef = Schema["DocumentRef"];
export interface RecordedResultViewProps {
  reference: ArtifactRef;
  branch: string;
  onReuse: (reference: ArtifactRef) => void;
  onOpenDocument: (reference: DocumentRef) => void;
  onOpenOntologyLabel?: (label: string) => void;
}

/** Grants authorize the payload, independently of access to the producer's history. */
export default function RecordedResultView(props: RecordedResultViewProps) {
  const { userId, isAuthenticated } = useAuth();
  if (!isAuthenticated || !userId) return <p role="status">Sign in to view this result.</p>;
  return <OwnedResult key={JSON.stringify([userId, props.branch, artifactRefKey(props.reference)])} ownerId={userId} {...props} />;
}

function OwnedResult({ ownerId, reference, branch, onReuse, onOpenDocument, onOpenOntologyLabel }: RecordedResultViewProps & { ownerId: string }) {
  const api = useBackendClient();
  const [contextRequested, setContextRequested] = useState(false);
  const result = useQuery({
    queryKey: ["recorded-result", ownerId, branch, reference], retry: false, gcTime: 0,
    queryFn: async ({ signal }) => {
      const selected = requireData(await api.POST("/api/results/read", { body: { reference }, signal }));
      if (!sameArtifactRef(selected.reference, reference)) throw new Error("The server returned a different recorded result.");
      return selected;
    },
  });
  const context = useQuery({
    queryKey: ["recorded-result-context", ownerId, branch, reference], retry: false, gcTime: 0,
    enabled: contextRequested && !!result.data && !result.error,
    queryFn: async ({ signal }): Promise<{ documents: DocumentRef[]; source?: Schema["SourceDocument"] }> => {
      if (reference.kind === "annotations") {
        const history = requireData(await api.POST("/api/results/history", { body: reference, signal }));
        const checkpoint = history.checkpoints.find(item => item.result && sameArtifactRef(item.result.reference, reference));
        if (!reference.origin || history.prepared.run_id !== reference.origin.attempt_id
          || !checkpoint || checkpoint.run_id !== reference.origin.attempt_id || checkpoint.step_id !== reference.origin.stage_id)
          throw new Error("The recorded source context does not match this result.");
        return { documents: history.prepared.documents.map(source => source.document),
          source: history.prepared.documents.length === 1 ? history.prepared.documents[0] : undefined };
      }
      const lineage = requireData(await api.POST("/api/results/lineage", { body: reference, signal }));
      if (!sameArtifactRef(lineage.result, reference)
        || (reference.origin && lineage.run_id !== reference.origin.attempt_id))
        throw new Error("The recorded lineage does not match this result.");
      return { documents: lineage.documents };
    },
  });
  if (result.error) return <div role="alert">{result.error.message} <AppButton size="sm" onClick={() => void result.refetch()}>Retry</AppButton></div>;
  // Revalidate access before presenting a cached grant or allowing reuse.
  if (result.isFetching || !result.data) return <p role="status">Loading recorded result…</p>;
  const payload = result.data.payload;
  const origin = reference.origin;
  const draft = reference.kind === "annotations" ? annotationDraft(payload) : undefined;
  const questions = Array.isArray(payload.questions) ? payload.questions.flatMap(question =>
    typeof question === "string" ? [question] : question && typeof question === "object" && "question" in question
      && typeof question.question === "string" ? [question.question] : []) : undefined;
  return <section className="space-y-4 p-4" aria-label="Recorded result">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="app-title text-xl font-semibold">Recorded {reference.kind} result</h2>
      <AppButton size="sm" onClick={() => onReuse(reference)}>Reuse in pipeline</AppButton>
    </header>
    <dl className="app-help-text">
      <dt>Producer</dt><dd>{reference.producer_id}</dd>
      <dt>Result hash</dt><dd className="break-all">{reference.sha256}</dd>
      {origin && <>
        <dt>Recorded thread</dt><dd>{origin.thread_id}</dd>
        <dt>Recorded attempt</dt><dd>{origin.attempt_id}</dd>
        <dt>Recorded item</dt><dd>{origin.item_id}</dd>
        <dt>Recorded stage</dt><dd>{origin.stage_id}</dd>
        {origin.draft_revision != null && <><dt>Draft revision</dt><dd>{origin.draft_revision}</dd></>}
        {origin.created_at && <><dt>Recorded at</dt><dd>{origin.created_at}</dd></>}
      </>}
    </dl>
    <ResultProvenance reference={reference} branch={branch} />
    {questions && <CQ competency_questions={questions} />}
    {["tbox", "abox", "shapes"].map(field => typeof payload[field] === "string" && <details key={field} open>
      <summary>{field}</summary><TtlMonacoEditor rawTtl={payload[field] as string} />
    </details>)}
    {draft && (context.data?.source && !context.error
      ? <AnnotationResult draft={draft} source={context.data.source} onOpenOntologyLabel={onOpenOntologyLabel} />
      : <section aria-label="Recorded annotation labels"><p className="app-help-text">Load recorded context to place annotations on their frozen source.</p>
        {[draft.header, ...draft.subentries].map((entities, index) => <div key={index}>
          <h3 className="app-section-title">{index === 0 ? "Header" : `Segment ${index}`}</h3>
          <ul>{entities.map((entity, position) => <li key={position}>{onOpenOntologyLabel
            ? <button type="button" className="underline" onClick={() => onOpenOntologyLabel(entity.type)}>{entity.type}</button>
            : entity.type}: {entity.value}</li>)}</ul>
        </div>)}
      </section>)}
    {origin && <section aria-label="Recorded context" className="space-y-2">
      <AppButton size="sm" disabled={context.isFetching} onClick={() => {
        if (contextRequested) void context.refetch(); else setContextRequested(true);
      }}>{contextRequested ? "Reload recorded context" : "Load recorded context"}</AppButton>
      <p className="app-help-text">Context requires access to the producing thread. Viewing and reuse do not.</p>
      {context.isFetching && <p role="status">Loading recorded context…</p>}
      {context.error && <p role="alert">Recorded context unavailable: {context.error.message}</p>}
      {!context.error && !context.isFetching && context.data?.documents.map(document => <AppButton size="sm"
        key={JSON.stringify(document)} onClick={() => onOpenDocument(document)}>
        Open {document.document_id} · {document.revision}
      </AppButton>)}
    </section>}
    {result.data.report.issues?.map((issue, index) => <p key={index} className="app-help-text">{issue.message}</p>)}
    <details><summary>Recorded payload</summary><pre className="overflow-auto">{JSON.stringify(payload, null, 2)}</pre></details>
  </section>;
}
