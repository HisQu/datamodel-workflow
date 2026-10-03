import { useState } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import type { components } from "../api/schema.generated";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import type { DocumentIdentity, DocumentRef } from "./references";
import { referenceKey } from "./references";

export interface DocumentSelectionProps {
  onSelect: (reference: DocumentIdentity | DocumentRef) => void;
  corpusId?: string;
  vocabulary?: components["schemas"]["CorpusVocabulary"];
}

export default function DocumentSelection({ onSelect, corpusId = "", vocabulary }: DocumentSelectionProps) {
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [identity, setIdentity] = useState("");
  const [corpus, setCorpus] = useState(corpusId);
  const results = useInfiniteQuery({
    queryKey: ["corpus-records", search], initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam, signal }) => requireData(await api.GET("/api/corpus/records", {
      params: { query: { q: search, limit: 25, after: pageParam } }, signal,
    })),
    getNextPageParam: page => page.next_after ?? undefined,
  });
  return <section className="space-y-3" aria-label="Choose a document">
    <form className="flex gap-2" onSubmit={event => { event.preventDefault(); setSearch(query); }}>
      <label className="flex-1">Search {vocabulary?.document_plural ?? "documents"}
        <input className={FORM_CONTROL_CLASS} value={query} onChange={event => setQuery(event.target.value)} />
      </label>
      <AppButton type="submit">Search</AppButton>
    </form>
    {results.isPending && <p role="status">Loading documents…</p>}
    {results.error && <p role="alert">{results.error.message}</p>}
    <ul className="space-y-2">{results.data?.pages.flatMap(page => page.items).map(item =>
      <li key={referenceKey(item.current)}><AppButton onClick={() => onSelect(item.current)}>
        {item.document_id}</AppButton><p className="text-sm whitespace-pre-wrap">{item.preview}</p></li>)}</ul>
    {results.hasNextPage && <AppButton disabled={results.isFetchingNextPage}
      onClick={() => void results.fetchNextPage()}>More documents</AppButton>}
    <details><summary>Open by document identity</summary>
      <form className="space-y-2" onSubmit={event => {
        event.preventDefault(); if (corpus.trim() && identity.trim())
          onSelect({ corpus_id: corpus.trim(), document_id: identity.trim() });
      }}>
        <label>Corpus ID<input className={FORM_CONTROL_CLASS} value={corpus}
          onChange={event => setCorpus(event.target.value)} required /></label>
        <label>Document ID<input className={FORM_CONTROL_CLASS} value={identity}
          onChange={event => setIdentity(event.target.value)} required /></label>
        <AppButton type="submit">Open document</AppButton>
      </form>
    </details>
  </section>;
}
