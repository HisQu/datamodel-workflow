import { useState } from "react";
import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";
import useBackendClient, { requireData } from "../api/useBackendClient";
import type { components } from "../threads/api.generated";
import TextField from "../components/TextField";
import CQ from "../components/CQ";
import AnnotationResult, { annotationDraft } from "../discussions/AnnotationResult";
import TtlMonacoEditor from "../components/ontology/TtlMonacoEditor";
import AppButton from "../components/ui/AppButton";
import SourceRevisionPanel from "../components/source/SourceRevisionPanel";
import { sameDocumentRef } from "../types/documentRef";

type Schema = components["schemas"];
type Result = Schema["AcceptedDocumentResult"];
export type DocumentIdentity = Pick<Schema["DocumentRef"], "corpus_id" | "document_id"> & Partial<Schema["DocumentRef"]>;

export interface DocumentWorkspaceProps {
  reference?: DocumentIdentity;
  branch: string;
  vocabulary?: Schema["CorpusVocabulary"];
  onOpenResult: (reference: Schema["ArtifactRef"]) => void;
  onNewThread: (documentId: string) => void;
  onOpenDocument?: (reference: Schema["DocumentRef"]) => void;
  onOpenOntologyLabel?: (label: string) => void;
}

/** Patrick's source and result viewers over neutral, revision-bound document reads. */
export default function DocumentWorkspace(props: DocumentWorkspaceProps) {
  const { userId } = useAuth();
  return <DocumentContent key={JSON.stringify([userId, props.reference, props.branch])} {...props} />;
}

function DocumentContent({ reference, branch, vocabulary, onOpenResult, onNewThread, onOpenDocument, onOpenOntologyLabel }: DocumentWorkspaceProps) {
  const { userId } = useAuth();
  const { t } = useTranslation();
  const api = useBackendClient();
  const queries = useQueryClient();
  const [type, setType] = useState("");
  const [saveError, setSaveError] = useState("");
  const source = useQuery({
    queryKey: ["document", userId, reference, branch], enabled: !!reference && !!userId,
    queryFn: async ({ signal }) => {
      if (!reference) throw new Error("Select a document.");
      const result = requireData(await api.GET("/api/corpus/documents", {
        params: { query: { corpus_id: reference.corpus_id, document_id: reference.document_id,
          revision: reference.revision, branch } }, signal,
      }));
      const actual = result.source.revision.document;
      if (reference.document_id !== actual.document_id || reference.corpus_id !== actual.corpus_id
        || (reference.revision && reference.revision !== actual.revision)
        || (reference.project_id && reference.project_id !== actual.project_id)
        || (reference.text_sha256 && reference.text_sha256 !== actual.text_sha256))
        throw new Error("The source differs from the selected document revision.");
      return result;
    },
  });
  const selected = source.error ? undefined : source.data?.source.revision;
  const selectedIsCurrent = !!selected && !!source.data && sameDocumentRef(selected.document, source.data.source.current);
  const editor = useQuery({
    queryKey: ["document-editor-source", userId, selected?.document, branch],
    enabled: selectedIsCurrent && !!userId,
    queryFn: async ({ signal }) => {
      if (!selected) throw new Error("Load the source before editing it.");
      // The legacy editor is scoped to the installed corpus and accepts only an ID.
      // Prove that its authority resolves the same exact document before mounting it.
      const result = requireData(await api.GET("/api/corpus/source", {
        params: { query: { document_id: selected.document.document_id } }, signal,
      }));
      if (!result.activated || !sameDocumentRef(result.current, selected.document)
        || !sameDocumentRef(result.revision.document, selected.document))
        throw new Error("Source editing is unavailable for this document identity. Reload the selected source.");
      return result;
    },
  });
  const results = useInfiniteQuery({
    queryKey: ["document-results", userId, source.data?.source.revision.document, reference, branch, type],
    enabled: !!source.data && !source.error && !!userId, initialPageParam: undefined as string | undefined,
    queryFn: async ({ signal, pageParam }) => {
      if (!source.data) throw new Error("Load the source before its results.");
      const result = requireData(await api.GET("/api/corpus/documents/{document_key}/results", {
        params: { path: { document_key: source.data.source.document_key },
          query: { revision: reference?.revision, branch, type: type || undefined, limit: 25, after: pageParam } }, signal,
      }));
      if (result.document_key !== source.data.source.document_key
        || !sameDocumentRef(result.selected, source.data.source.revision.document))
        throw new Error("Results belong to a different source revision.");
      return result;
    },
    getNextPageParam: page => page.next_after ?? undefined,
  });
  function revisionSaved(saved: Schema["DocumentRef"]) {
    if (!selected || saved.project_id !== selected.document.project_id || saved.corpus_id !== selected.document.corpus_id
      || saved.document_id !== selected.document.document_id) {
      setSaveError("The saved source belongs to a different document. Selection was not changed.");
      return;
    }
    setSaveError("");
    void queries.invalidateQueries({ predicate: query => {
      if (!["document", "document-results", "annotation-source", "document-editor-source"].includes(String(query.queryKey[0]))
        || query.queryKey[1] !== userId) return false;
      const document = query.queryKey[2] as DocumentIdentity | undefined;
      return !!document && document.corpus_id === saved.corpus_id && document.document_id === saved.document_id
        && (!document.project_id || document.project_id === saved.project_id);
    } });
    onOpenDocument?.(saved);
  }
  if (!reference) return <p className="app-help-text p-4">{t("mainContent.noneSelected")}</p>;
  if (!userId) return <p role="status">Sign in to view this document.</p>;
  const types = Array.from(new Set(["annotations", "model", "extraction", "cqs", ...source.data?.results.items.map(item => item.result_type) ?? []]));
  return <article className="space-y-8 p-4" aria-label={`${vocabulary?.document_singular ?? "Document"} ${reference.document_id}`}>
    <header className="flex items-center justify-between gap-3">
      <h2 className="app-title text-xl font-bold">{reference.document_id}</h2>
      <AppButton size="sm" onClick={() => onNewThread(reference.document_id)}>{t("threads.new")}</AppButton>
    </header>
    {source.isPending && <p role="status">{t("common.loading")}</p>}
    {source.error && <p role="alert" className="app-error-text">{source.error.message}</p>}
    {selected && <>
      <TextField text={selected.sections.join("\n\n")} />
      <details><summary>{t("sourceRevisions.title")}</summary>
        <p className="app-help-text">{selected.document.revision}</p>
        {selectedIsCurrent && editor.isPending && <p role="status">Checking source editing identity…</p>}
        {selectedIsCurrent && editor.error && <p role="alert">{editor.error.message}</p>}
        {selectedIsCurrent && editor.data && !editor.error && <SourceRevisionPanel
          key={JSON.stringify(selected.document)} documentId={reference.document_id} onRevisionSaved={revisionSaved} />}
        {saveError && <p role="alert">{saveError}</p>}
      </details>
      <section className="space-y-4" aria-label="Accepted results">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="app-title font-semibold">{t("sourceRevisions.existingResults")}</h3>
          <select className="app-input" aria-label="Result type" value={type} onChange={event => setType(event.target.value)}>
            <option value="">{t("threads.allResults", { defaultValue: "All results" })}</option>
            {types.map(kind => <option value={kind} key={kind}>{kind}</option>)}
          </select>
        </div>
        {results.isPending && <p role="status">{t("common.loading")}</p>}
        {results.error && <p role="alert">{results.error.message}</p>}
        {!results.error && results.data?.pages.flatMap(page => page.items).map(item => <AcceptedResult key={item.receipt.operation_id}
          result={item} branch={branch} onOpenResult={onOpenResult} onOpenOntologyLabel={onOpenOntologyLabel} />)}
        {!results.error && results.data && results.data.pages.every(page => page.items.length === 0) && <p className="app-help-text">{t("threads.noResults", { defaultValue: "No accepted results yet." })}</p>}
        {!results.error && results.hasNextPage && <AppButton disabled={results.isFetchingNextPage} onClick={() => void results.fetchNextPage()}>{t("threads.loadMore")}</AppButton>}
      </section>
    </>}
  </article>;
}

function AcceptedResult({ result, branch, onOpenResult, onOpenOntologyLabel }: {
  result: Result; branch: string;
  onOpenResult: (reference: Schema["ArtifactRef"]) => void;
  onOpenOntologyLabel?: (label: string) => void;
}) {
  const payload = result.result.payload;
  const { t } = useTranslation();
  return <section className="app-divider-top space-y-3 pt-4" aria-label={`${result.result_type} result`}>
    <header className="flex items-center justify-between gap-3"><h4 className="font-semibold">{result.result_type}</h4>
      <AppButton size="sm" onClick={() => onOpenResult(result.result.reference)}>{t("threads.view")}</AppButton></header>
    {!result.matches_selected_revision && <p className="app-help-text">{t("sourceRevisions.historicalResult", { defaultValue: "Recorded on an earlier source revision." })}</p>}
    {!result.current_acceptance && <p className="app-help-text">{t("sourceRevisions.supersededAcceptance", { defaultValue: "Superseded acceptance." })}</p>}
    {result.result_type === "annotations" && result.documents.length === 1
      ? <RecordedAnnotations reference={result.documents[0]} payload={payload} branch={branch} onOpenOntologyLabel={onOpenOntologyLabel} />
      : <>
        {Array.isArray(payload.questions) && <CQ competency_questions={payload.questions.flatMap(question =>
          question && typeof question === "object" && "question" in question && typeof question.question === "string" ? [question.question] : [])} />}
        {["tbox", "abox", "shapes"].map(field => typeof payload[field] === "string" && <details key={field}>
          <summary>{field}</summary><TtlMonacoEditor rawTtl={payload[field] as string} height={300} /></details>)}
      </>}
  </section>;
}

function RecordedAnnotations({ reference, branch, payload, onOpenOntologyLabel }: {
  reference: Schema["DocumentRef"]; branch: string; payload: Schema["StepResult"]["payload"];
  onOpenOntologyLabel?: (label: string) => void;
}) {
  const api = useBackendClient();
  const { userId } = useAuth();
  const source = useQuery({ queryKey: ["annotation-source", userId, reference, branch], queryFn: async ({ signal }) => {
    const result = requireData(await api.GET("/api/corpus/documents", {
      params: { query: { corpus_id: reference.corpus_id, document_id: reference.document_id, revision: reference.revision, branch } }, signal,
    }));
    if (!sameDocumentRef(reference, result.source.revision.document)) throw new Error("Annotation source identity differs.");
    return result.source.revision;
  } });
  if (source.error) return <p role="alert">{source.error.message}</p>;
  if (!source.data) return <p role="status">Loading annotations…</p>;
  const draft = annotationDraft(payload);
  if (!draft) return <p role="alert">The recorded annotation payload is invalid.</p>;
  if (draft.subentries.length + 1 !== source.data.sections.length)
    return <p role="alert">Annotation sections differ from the recorded source.</p>;
  // A display-only SourceDocument over the exact stored revision, using the
  // backend's newline join and codepoint section boundaries. Its alias is never submitted as evidence.
  let offset = 0;
  const frozen: Schema["SourceDocument"] = { source_id: "accepted-document-display", document: reference,
    text: source.data.sections.join("\n"), segments: source.data.sections.flatMap((text, index) => {
      const start = offset, end = start + Array.from(text).length;
      offset = end + 1;
      return text ? [{ document: reference, segment_id: index === 0 ? "header" : `subentry-${index}`, start, end }] : [];
    }) };
  return <AnnotationResult draft={draft} source={frozen} onOpenOntologyLabel={onOpenOntologyLabel} />;
}
