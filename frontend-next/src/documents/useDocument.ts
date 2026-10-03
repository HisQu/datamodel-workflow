import { queryOptions, useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import type { DocumentIdentity } from "../sources/references";
import { referenceKey } from "../sources/references";

/** One query and identity boundary for document panes and accepted source overlays. */
export function documentQuery(reference: DocumentIdentity, branch: string) {
  return queryOptions({
    queryKey: ["document", referenceKey(reference), branch],
    queryFn: async ({ signal }) => {
      const view = requireData(await api.GET("/api/corpus/documents", {
        params: { query: { corpus_id: reference.corpus_id, document_id: reference.document_id,
          revision: reference.revision, branch } }, signal,
      }));
      const actual = view.source.revision.document;
      if (reference.corpus_id !== actual.corpus_id || reference.document_id !== actual.document_id ||
        (reference.revision !== undefined && reference.revision !== actual.revision) ||
        (reference.project_id !== undefined && reference.project_id !== actual.project_id) ||
        (reference.text_sha256 !== undefined && reference.text_sha256 !== actual.text_sha256))
        throw new Error("The document response differs from the requested source identity.");
      return view;
    },
  });
}

export function useDocument(reference: DocumentIdentity, branch: string) {
  return useQuery(documentQuery(reference, branch));
}
