import { useCallback, useState } from "react";
import { readItemListing } from "../../../api/content/processItemsApi";
import { listSourceDocuments } from "../../../api/content/sourcesApi";
import { listMemories } from "../../../api/threads/memoriesApi";
import { useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { formatDocumentVersionRef } from "../../../shared/references/contentReferences";
import { useCorpusSelection } from "../../sources/corpus/corpusSelectionContext";
import { MAXIMUM_SUGGESTIONS_PER_KIND, type NamedSuggestion, type SuggestionQuery } from "./suggestions";

export interface LoadedSuggestions {
  /** Artifacts, tools, skills and prompts of the project's latest content, and its active memories. */
  readonly catalogue: readonly NamedSuggestion[];
  /** Documents of the chosen corpus that the server matched to the `@` query. */
  readonly documents: readonly NamedSuggestion[];
  /** A source could not be read; the others still suggest. */
  readonly someFailed: boolean;
}

type CatalogueKind = "artifact" | "tool" | "skill" | "prompt";
const CATALOGUE_KINDS: ReadonlySet<string> = new Set<CatalogueKind>(["artifact", "tool", "skill", "prompt"]);
const isCatalogueKind = (kind: string): kind is CatalogueKind => CATALOGUE_KINDS.has(kind);
const NOTHING = (): Promise<readonly NamedSuggestion[]> => Promise.resolve([]);

/**
 * The project content the composer suggests (F21), read lazily: nothing before the first
 * `@` or `/`; then the item listing (and, after `@`, the memories) once while the composer
 * is shown, and the chosen corpus's documents per `@` query, one bounded page. A changed
 * query aborts the previous document read (`useLoad`).
 */
export function useSuggestionSources(query: SuggestionQuery | null, projectId: string): LoadedSuggestions {
  const [wanted, setWanted] = useState({ items: false, memories: false });
  const wantsMemories = query?.trigger === "@";
  if (query !== null && (!wanted.items || (wantsMemories && !wanted.memories))) {
    setWanted({ items: true, memories: wanted.memories || wantsMemories });
  }

  const loadItems = useCallback(
    (signal: AbortSignal) => (wanted.items ? readItemListing(projectId, signal).then(catalogueItems) : NOTHING()),
    [wanted.items, projectId],
  );
  const loadMemories = useCallback(
    (signal: AbortSignal) =>
      wanted.memories
        ? listMemories(projectId, "active", null, signal).then((memories) =>
            memories.map((memory): NamedSuggestion => ({ kind: "memory", reference: memory.memoryId, name: memory.title })),
          )
        : NOTHING(),
    [wanted.memories, projectId],
  );

  const { selectedProjectId } = useProjects();
  const { selectedCorpus } = useCorpusSelection();
  // The chosen corpus belongs to the chosen project; a Thread of another project has none.
  const corpusVersion = selectedProjectId === projectId ? (selectedCorpus?.latestVersion ?? null) : null;
  const collectionId = corpusVersion?.collectionId ?? null;
  const commit = corpusVersion?.commit ?? null;
  const documentQuery = query?.trigger === "@" ? query.query : null;
  const loadDocuments = useCallback(
    (signal: AbortSignal) =>
      documentQuery === null || collectionId === null || commit === null
        ? NOTHING()
        : listSourceDocuments(
            { corpusVersion: { collectionId, commit }, query: documentQuery === "" ? undefined : documentQuery, offset: 0, limit: MAXIMUM_SUGGESTIONS_PER_KIND },
            signal,
          ).then((page) => page.documents.map((document): NamedSuggestion => ({ kind: "document", reference: formatDocumentVersionRef(document.ref), name: document.key }))),
    [documentQuery, collectionId, commit],
  );

  const items = useLoad(loadItems).state;
  const memories = useLoad(loadMemories).state;
  const documents = useLoad(loadDocuments).state;
  const loaded = (state: typeof items) => (state.status === "loaded" ? state.value : []);
  return {
    catalogue: [...loaded(items), ...loaded(memories)],
    documents: loaded(documents),
    someFailed: [items, memories, documents].some((state) => state.status === "failed"),
  };
}

function catalogueItems(listing: Awaited<ReturnType<typeof readItemListing>>): NamedSuggestion[] {
  return [...listing.values()].flatMap((item) => (isCatalogueKind(item.kind) ? [{ kind: item.kind, reference: item.reference, name: item.name }] : []));
}
